"""State and history validation used by every workflow that touches data/.

Every mutation of data/city.json, data/history.json, or data/events/index.json
must pass these checks before it is committed. They are intentionally strict:
a simulation that produces a value out of range, a building count below zero,
or a duplicate law id is a bug and must not be persisted.
"""

from . import catalog
from .apply import validate_proposal

_RESOURCE_BOUNDS = {
    "happiness": (0, 100), "pollution": (0, 100), "energy": (0, 100),
    "food": (0, 100), "services": (0, 100), "employment": (0, 100),
    "unemployment": (0, 100),
}


def validate_state(state):
    """Return a list of human-readable errors (empty means valid)."""
    errors = []
    if not isinstance(state, dict):
        return ["state must be an object"]
    stats = state.get("stats", {})
    if not isinstance(stats, dict):
        errors.append("stats must be an object")
    else:
        if not isinstance(stats.get("population"), int) or stats["population"] < 1:
            errors.append(f"stats.population must be a positive integer (got {stats.get('population')!r})")
        if not isinstance(stats.get("treasury"), int):
            errors.append(f"stats.treasury must be an integer (got {stats.get('treasury')!r})")
        for key, (low, high) in _RESOURCE_BOUNDS.items():
            value = stats.get(key)
            if not isinstance(value, (int, float)) or not (low <= value <= high):
                errors.append(f"stats.{key} must be within [{low}, {high}] (got {value!r})")
        if not isinstance(stats.get("housing"), int) or stats["housing"] < 0:
            errors.append(f"stats.housing must be a non-negative integer (got {stats.get('housing')!r})")
        if not isinstance(stats.get("jobs", 0), int) or stats.get("jobs", 0) < 0:
            errors.append(f"stats.jobs must be a non-negative integer (got {stats.get('jobs')!r})")
        budget = stats.get("budget", {})
        if not isinstance(budget, dict):
            errors.append("stats.budget must be an object")
        else:
            total = 0
            for key, value in budget.items():
                if key not in catalog.BUDGET_CATEGORIES:
                    errors.append(f"stats.budget has unknown category {key!r}")
                elif not isinstance(value, (int, float)) or not (0 <= value <= 4):
                    errors.append(f"stats.budget.{key} must be 0-4 (got {value!r})")
                else:
                    total += value
            if total > 5:
                errors.append(f"stats.budget sums to {total}, the constitutional cap is 5")

    buildings = state.get("buildings", {})
    if not isinstance(buildings, dict):
        errors.append("buildings must be an object")
    else:
        for key, value in buildings.items():
            if key not in catalog.BUILDINGS:
                errors.append(f"buildings has unknown type {key!r}")
            elif not isinstance(value, int) or value < 0:
                errors.append(f"buildings.{key} must be a non-negative integer (got {value!r})")

    laws = state.get("laws", [])
    if not isinstance(laws, list):
        errors.append("laws must be an array")
    else:
        seen_ids = set()
        for law in laws:
            law_id = law.get("id")
            if not isinstance(law_id, str) or not law_id:
                errors.append("every law needs a string id")
            elif law_id in seen_ids:
                errors.append(f"duplicate law id {law_id!r}")
            seen_ids.add(law_id)
            for key, value in (law.get("effects") or {}).items():
                if key not in catalog.LAW_EFFECT_KEYS:
                    errors.append(f"law {law_id!r} uses unknown effect key {key!r}")
                elif not isinstance(value, (int, float)):
                    errors.append(f"law {law_id!r} effect {key!r} must be numeric")

    if not isinstance(state.get("day"), int) or state["day"] < 0:
        errors.append(f"day must be a non-negative integer (got {state.get('day')!r})")
    return errors


def validate_history(history):
    """Return a list of errors for data/history.json."""
    errors = []
    if not isinstance(history, list):
        return ["history must be an array"]
    days = set()
    for index, record in enumerate(history):
        if not isinstance(record, dict):
            errors.append(f"history[{index}] is not an object")
            continue
        day = record.get("day")
        if not isinstance(day, int):
            errors.append(f"history[{index}] has no integer day")
        elif day in days:
            errors.append(f"history has duplicate day {day}")
        days.add(day)
        snapshot = record.get("snapshot")
        if snapshot is None:
            errors.append(f"history[{index}] has no snapshot")
        elif isinstance(snapshot, dict):
            errors.extend(f"history[{index}] {message}" for message in validate_state(snapshot))
    return errors


def validate_events_index(events_index):
    """Return a list of errors for data/events/index.json."""
    errors = []
    if not isinstance(events_index, dict):
        return ["events index must be an object"]
    for event_id, record in events_index.items():
        if event_id != record.get("id"):
            errors.append(f"events index key {event_id!r} does not match record id {record.get('id')!r}")
    return errors


def validate_proposal_file(path, data):
    """Return a list of errors for one proposals/*.json file."""
    errors = validate_proposal(data)
    return [f"{path}: {message}" for message in errors]
