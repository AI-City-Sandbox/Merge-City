"""Adoption and execution of accepted proposals (laws, policies, buildings).

This module turns validated proposal JSON (from `proposals/*.json`) into city
state. It is intentionally strict: unknown fields are ignored, out-of-range
values raise, and buildings have hard per-day limits so that a merged PR can
only ever produce a bounded, reviewable state change.
"""

import re
from copy import deepcopy

from . import catalog, util

SLUG_RE = re.compile(r"^[a-z0-9-]{3,40}$")
MAX_UNITS_PER_BUILDING_PER_DAY = 3
MAX_LAWS_PER_DAY = 5
MAX_BUDGET_CATEGORY = 4

_BUILDING_EFFECTS = (
    "housing", "food", "energy", "energy_use", "pollution",
    "jobs", "income", "happiness", "services", "maintenance",
)


def validate_proposal(data):
    """Validate a proposal dict. Returns a list of error strings (empty = OK)."""
    errors = []
    if not isinstance(data, dict):
        return ["proposal root must be an object"]

    proposal_type = data.get("type")
    if proposal_type not in ("building", "law", "repeal", "budget", "event_response"):
        errors.append(f"type must be one of building|law|repeal|budget|event_response (got {proposal_type!r})")

    title = data.get("title")
    if not isinstance(title, str) or not (5 <= len(title) <= 80):
        errors.append("title must be a string of 5-80 characters")
    if not SLUG_RE.match(data.get("slug", "")):
        errors.append("slug must match [a-z0-9-]{3,40}")

    if proposal_type == "building":
        building = data.get("building")
        if building not in catalog.BUILDINGS:
            errors.append(f"building must be one of {sorted(catalog.BUILDINGS)} (got {building!r})")
        if not isinstance(data.get("units"), int) or data.get("units", 0) < 1:
            errors.append("units must be a positive integer")
    elif proposal_type == "law":
        effects = data.get("effects", {})
        if not isinstance(effects, dict) or not effects:
            errors.append("effects must be a non-empty object of allowed keys")
        else:
            for key, value in effects.items():
                if key not in catalog.LAW_EFFECT_KEYS:
                    errors.append(f"effect key {key!r} not allowed (allowed: {', '.join(catalog.LAW_EFFECT_KEYS)})")
                elif not isinstance(value, (int, float)):
                    errors.append(f"effect {key!r} must be numeric")
    elif proposal_type == "repeal":
        law_id = data.get("law_id")
        if not isinstance(law_id, str) or not law_id:
            errors.append("law_id must be the id (or slug) of the law to repeal")
    elif proposal_type == "budget":
        budget = data.get("budget", {})
        for key, value in budget.items():
            if key not in catalog.BUDGET_CATEGORIES:
                errors.append(f"budget category {key!r} not allowed (allowed: {', '.join(catalog.BUDGET_CATEGORIES)})")
            elif not isinstance(value, int) or not (0 <= value <= MAX_BUDGET_CATEGORY):
                errors.append(f"budget category {key!r} must be an integer 0-{MAX_BUDGET_CATEGORY}")
        missing = sorted(set(catalog.BUDGET_CATEGORIES) - set(budget))
        if missing:
            errors.append(f"a budget must set every category; missing: {', '.join(missing)}")
        elif sum(budget.values()) > 5:
            errors.append("the constitutional budget cap is 5 total across all categories")
    elif proposal_type == "event_response":
        event_id = data.get("event_id")
        if not isinstance(event_id, str) or not re.match(r"^day-\d+-[a-z0-9_]+$", event_id):
            errors.append("event_id must look like day-<n>-<event_type>")
        if not isinstance(data.get("response"), str) or data.get("response", "") not in (
            "repair", "clean_up", "clinics", "extinguish",
        ):
            errors.append("response must be one of repair|clean_up|clinics|extinguish")
        if not isinstance(data.get("cost"), int) or data.get("cost", 0) < 0:
            errors.append("cost must be a non-negative integer")

    return errors


def _bounded_effect(data, key, default):
    value = data.get(key, default)
    if not isinstance(value, (int, float)):
        raise ValueError(f"effect {key!r} must be numeric")
    if key in ("pollution_mod", "happiness_mod", "income_mod", "maintenance_mod", "employment_mod", "services_mod"):
        value = max(-25, min(25, value))
    elif key in ("tax_mod", "population_mod", "housing_mod", "food_mod", "energy_mod"):
        value = max(-10, min(10, value))
    return round(value, 2)


def _coerce_modifier_table(table):
    """Coerce policy modifier table defaults to a float-keyed dict (YAML safety)."""
    if table is None:
        return {}
    return {float(key): value for key, value in table.items()}


def _law_id(existing_ids, slug):
    """Deterministic law id: `law-<slug>`, disambiguated with a counter.

    Never random — the engine's reproducibility guarantee extends to ids.
    """
    candidate = f"law-{slug}"
    counter = 2
    while candidate in existing_ids:
        candidate = f"law-{slug}-{counter}"
        counter += 1
    return candidate


def apply_proposal(state, proposal, event_index, config):
    """Apply an accepted proposal to the city state.

    Returns `(record, errors)` where `record` describes the change (stored in
    history) and `errors` lists problems that made the proposal un-appliable.
    """
    proposal = deepcopy(proposal)
    ptype = proposal["type"]
    stats = state["stats"]

    if ptype == "building":
        building = proposal["building"]
        if building not in catalog.BUILDINGS:
            return None, [f"unknown building type {building!r}"]
        requested = proposal["units"]
        units = min(requested, MAX_UNITS_PER_BUILDING_PER_DAY)
        cost = units * catalog.BUILDINGS[building]["cost"]
        if stats["treasury"] < cost:
            return None, [f"insufficient treasury: {units}×{building} costs ₡{cost}, treasury holds ₡{stats['treasury']}"]
        stats["treasury"] -= cost
        state["buildings"][building] = state["buildings"].get(building, 0) + units
        record = {"type": "building", "building": building, "units": units, "cost": cost,
                  "total": state["buildings"][building]}
        if units != requested:
            record["requested"] = requested
            record["note"] = f"construction capped at {MAX_UNITS_PER_BUILDING_PER_DAY} units per day"
        return record, []

    if ptype == "law":
        existing_ids = {law.get("id") for law in state.get("laws", [])}
        law_id = _law_id(existing_ids, proposal["slug"])
        state.setdefault("laws", []).append({
            "id": law_id,
            "title": proposal["title"],
            "slug": proposal["slug"],
            "type": proposal.get("law_type", "policy"),
            "active": True,
            "effects": {
                key: _bounded_effect(proposal.get("effects", {}), key, 0)
                for key in catalog.LAW_EFFECT_KEYS if key in proposal.get("effects", {})
            },
            "proposed_by": proposal.get("proposed_by"),
            "day": proposal.get("_day"),
        })
        return {"type": "law", "id": law_id, "effects": proposal.get("effects", {})}, []

    if ptype == "repeal":
        law_id = proposal["law_id"]
        target = None
        for law in state.get("laws", []):
            if law.get("id") == law_id or law.get("slug") == law_id:
                target = law
                break
        if target is None:
            return None, [f"no law with id or slug {law_id!r}"]
        if not target.get("active", True):
            return None, [f"law {law_id!r} is already repealed"]
        target["active"] = False
        target["repealed_day"] = proposal.get("_day")
        return {"type": "repeal", "law_id": target["id"], "title": target.get("title")}, []

    if ptype == "budget":
        budget = {key: max(0, min(MAX_BUDGET_CATEGORY, int(value)))
                  for key, value in proposal.get("budget", {}).items()}
        missing = sorted(set(catalog.BUDGET_CATEGORIES) - set(budget))
        if missing:
            return None, [f"budget is missing categories: {', '.join(missing)}"]
        if sum(budget.values()) > 5:
            return None, [f"budget sums to {sum(budget.values())}, the constitutional cap is 5"]
        stats["budget"] = budget
        return {"type": "budget", "budget": budget}, []

    if ptype == "event_response":
        event_id = proposal["event_id"]
        entry = event_index.get(event_id)
        if entry is None:
            return None, [f"no event record found for {event_id!r}"]
        if entry.get("resolved"):
            return None, [f"event {event_id!r} was already resolved on day {entry['resolved']}"]
        now = proposal.get("_day")
        if entry.get("respond_by_day") is not None and now is not None and now > entry["respond_by_day"]:
            return None, [f"the response window for {event_id!r} closed on day {entry['respond_by_day']}"]
        response_id = proposal["response"]
        options = {option["id"]: option for option in entry.get("responses") or []}
        option = options.get(response_id)
        if option is None:
            return None, [f"response {response_id!r} is not valid for event {event_id!r}"]
        cost = int(option.get("cost", 0))
        stats["treasury"] -= cost
        for key, value in option.get("effects", {}).items():
            if key == "treasury":
                stats["treasury"] += int(value)
            elif key in ("happiness", "pollution"):
                stats[key] = util.clamp(round(stats[key] + value), 0, 100)
            elif key in ("population", "population_pct"):
                if key == "population":
                    stats["population"] = max(1, stats["population"] + int(value))
                else:
                    stats["population"] = max(1, round(stats["population"] * (1 + value / 100)))
        if option.get("repair"):
            state["buildings"]["road"] = state["buildings"].get("road", 0) + 1
        entry["resolved"] = now
        entry["resolution"] = {"response": response_id, "cost": cost, "day": now}
        return {"type": "event_response", "event_id": event_id, "response": response_id, "cost": cost}, []

    return None, [f"unknown proposal type {ptype!r}"]
