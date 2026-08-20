"""Random city events: the catalog, deterministic drawing, and effects.

Drawing is deterministic: the caller supplies a `random.Random` seeded from
the day, the pre-day city state, and the event salt in data/config.json.
Events only touch treasury, happiness, pollution, population, and buildings;
flow indexes (energy, food, ...) are recomputed from buildings every day, so
event shocks to them would silently evaporate.
"""

from . import util


def _condition_met(stats, key, rule):
    op, value = rule
    actual = stats.get(key)
    if actual is None:
        return True
    if op == "lt":
        return actual < value
    if op == "lte":
        return actual <= value
    if op == "gt":
        return actual > value
    if op == "gte":
        return actual >= value
    return True


EVENTS = [
    {
        "id": "clear_skies", "title": "Clear Skies", "weight": 10, "major": False,
        "flavor": "A perfectly ordinary day. The sun shines, the trams run on time, and nobody merges into main without review.",
        "effects": {"happiness": 2},
    },
    {
        "id": "tourists_arrive", "title": "Tourists Arrive", "weight": 6, "major": False,
        "flavor": "A delegation of sightseers from a neighboring repository floods the streets, spending coin everywhere.",
        "effects": {"treasury": 250, "happiness": 2, "pollution": 2},
    },
    {
        "id": "economic_boom", "title": "Economic Boom", "weight": 5, "major": False,
        "flavor": "A local startup ships version 1.0. Investment pours into the city.",
        "effects": {"treasury": 600, "happiness": 3},
    },
    {
        "id": "recession", "title": "Recession", "weight": 5, "major": False,
        "flavor": "The export branch stalls and orders dry up across Market Row.",
        "effects": {"treasury": -400, "happiness": -4},
    },
    {
        "id": "storm", "title": "Storm", "weight": 7, "major": True,
        "flavor": "A thunderstorm rolls in from the upstream coast. A road is washed out and a house loses its roof.",
        "effects": {"treasury": -300, "happiness": -4, "building_damage": {"road": 1, "house": 1}},
        "responses": [
            {"id": "repair", "title": "Emergency repairs (₡250)", "cost": 250, "repair": True,
             "effects": {"happiness": 2}},
        ],
    },
    {
        "id": "heat_wave", "title": "Heat Wave", "weight": 5, "major": False,
        "flavor": "Temperatures spike. Air conditioners run at full blast and the grid groans.",
        "effects": {"treasury": -100, "happiness": -3, "pollution": 5, "energy": -10},
    },
    {
        "id": "blackout", "title": "Infrastructure Failure", "weight": 4, "major": True,
        "flavor": "A transformer fails in the Old Town substation, plunging half the city into darkness.",
        "effects": {"treasury": -250, "happiness": -5, "pollution": 4, "energy": -20},
    },
    {
        "id": "strike", "title": "General Strike", "weight": 5, "major": False,
        "flavor": "The city's labor union walks out over working conditions. Production halts for the day.",
        "effects": {"income_mod": -50, "happiness": -3},
    },
    {
        "id": "housing_shortage", "title": "Housing Shortage", "weight": 6, "major": False,
        "conditions": {"_housing_gap": ["lte", 2]},
        "flavor": "Every apartment in the city is taken. Rents climb and newcomers are turned away.",
        "effects": {"happiness": -6, "population": -5},
    },
    {
        "id": "pollution_crisis", "title": "Pollution Crisis", "weight": 6, "major": True,
        "conditions": {"pollution": ["gt", 60]},
        "flavor": "Smog settles over the city. Doctors report a spike in respiratory complaints.",
        "effects": {"pollution": 8, "happiness": -6},
        "responses": [
            {"id": "clean_up", "title": "Emergency cleanup (₡400)", "cost": 400,
             "effects": {"pollution": -10, "happiness": 2}},
        ],
    },
    {
        "id": "flu_season", "title": "Flu Season", "weight": 4, "major": True,
        "conditions": {"population": ["gt", 60]},
        "flavor": "A nasty bug spreads through the city. Clinics fill up within hours.",
        "effects": {"population_pct": -3, "happiness": -5},
        "responses": [
            {"id": "clinics", "title": "Open emergency clinics (₡300)", "cost": 300,
             "effects": {"happiness": 3}},
        ],
    },
    {
        "id": "immigration_wave", "title": "Immigration Wave", "weight": 5, "major": False,
        "conditions": {"_housing_gap": ["gt", 15]},
        "flavor": "Word of the city's quality of life spreads. New residents arrive with suitcases.",
        "effects": {"population_pct": 2, "treasury": -50, "happiness": -2},
    },
    {
        "id": "festival", "title": "City Festival", "weight": 5, "major": False,
        "flavor": "The annual Merge Festival fills the parks with music and street food.",
        "effects": {"treasury": -150, "happiness": 5},
    },
    {
        "id": "tech_breakthrough", "title": "Tech Breakthrough", "weight": 3, "major": False,
        "flavor": "Researchers at the Tech Quarter publish a paper that makes the city's grid smarter.",
        "effects": {"treasury": 150, "happiness": 4, "pollution": -3},
    },
    {
        "id": "drought", "title": "Drought", "weight": 5, "major": False,
        "flavor": "Weeks without rain strain the reservoirs and the farms.",
        "effects": {"treasury": -150, "happiness": -3, "pollution": 2, "food": -15},
    },
    {
        "id": "election", "title": "Election Season", "weight": 3, "major": False,
        "conditions": {"population": ["gt", 50]},
        "flavor": "Campaign posters appear overnight. Citizens nominate candidates for Mayor in a GitHub Discussion — voters react 🎉 on the candidate's comment (see GOVERNANCE.md §3.3).",
        "effects": {"treasury": -50, "happiness": 2},
    },
    {
        "id": "volunteer_day", "title": "Volunteer Day", "weight": 4, "major": False,
        "flavor": "Half the city shows up to repaint the library, plant trees, and clear the parks. Civic pride spikes.",
        "effects": {"treasury": -100, "happiness": 3, "pollution": -4, "services": 4},
    },
    {
        "id": "refinery_fire", "title": "Refinery Fire", "weight": 3, "major": True,
        "conditions": {"pollution": ["gt", 40]},
        "flavor": "A fire at the harbor refinery sends black smoke over the city. The air is barely breathable.",
        "effects": {"treasury": -300, "happiness": -5, "pollution": 14},
        "responses": [
            {"id": "extinguish", "title": "Deploy the fire brigade (₡350)", "cost": 350,
             "effects": {"pollution": -8, "happiness": 2}},
        ],
    },
]


def eligible_events(state):
    """Events whose conditions hold for the given state."""
    stats = dict(state["stats"])
    stats["_housing_gap"] = stats.get("housing", 0) - stats.get("population", 0)
    return [
        event for event in EVENTS
        if all(_condition_met(stats, key, rule) for key, rule in event.get("conditions", {}).items())
    ]


def draw_event(rng, state):
    """Deterministically draw an event, weighted by catalog weights."""
    eligible = eligible_events(state)
    weighted = []
    for event in eligible:
        weighted.extend([event] * event["weight"])
    return rng.choice(weighted)


def make_event_record(event, day):
    """Build the persistent event record (before its effects are applied)."""
    return {
        "id": f"day-{day}-{event['id']}",
        "day": day,
        "type": event["id"],
        "title": event["title"],
        "flavor": event["flavor"],
        "major": event["major"],
        "effects": event.get("effects", {}),
        "responses": event.get("responses"),
        "respond_by_day": day + 2 if event.get("responses") else None,
        "damage": {},
        "issue": None,
        "resolved": None,
    }


def apply_event(state, event, day, record=None):
    """Apply an event to the city state and return its persistent record.

    `record` (from `make_event_record`) may be passed in so callers that
    registered the event before applying proposals keep one shared object.
    """
    record = record if record is not None else make_event_record(event, day)
    effects = event.get("effects", {})
    stats = state["stats"]

    stats["treasury"] += int(effects.get("treasury", 0))
    stats["happiness"] = util.clamp(round(stats["happiness"] + effects.get("happiness", 0)), 0, 100)
    stats["pollution"] = util.clamp(round(stats["pollution"] + effects.get("pollution", 0)), 0, 100)
    stats["population"] = max(0, stats["population"] + int(effects.get("population", 0)))
    stats["population"] = round(stats["population"] * (1 + effects.get("population_pct", 0) / 100))
    housing = stats.get("housing", 0)
    if housing > 0:
        stats["population"] = min(stats["population"], round(housing * 1.25))
    for key in ("energy", "food"):
        if key in effects:
            stats[key] = util.clamp(round(stats[key] + effects[key]), 0, 100)
    if effects.get("services"):
        stats["services"] = util.clamp(round(stats["services"] + effects["services"]), 0, 100)
    if effects.get("income_mod"):
        stats["_event_income_mod"] = effects["income_mod"]

    damage = dict(effects.get("building_damage", {}))
    if damage and not any(state["buildings"].get(building, 0) > 0 for building in damage):
        damage = {}
        stats["treasury"] -= 400
        record["flavor"] += " With nothing left to damage, the city paid in coin: ₡400 in emergency costs."
    for building, amount in damage.items():
        current = state["buildings"].get(building, 0)
        removed = min(current, amount)
        state["buildings"][building] = current - removed
        record["damage"][building] = removed
    return record


def render_event_body(record, state, repo_url):
    """Markdown issue body announcing an event."""
    lines = [
        f"## {record['title']} — Day {record['day']}",
        "",
        record["flavor"],
        "",
        f"**Effects:** {_render_effects(record['effects'])}",
    ]
    if record["damage"]:
        lines.append("**Damage:** " + ", ".join(f"{b} ×{n}" for b, n in record["damage"].items()))
    lines.append("")
    lines.append(
        f"**Citizens:** {state['stats']['population']} · **Treasury:** ₡{state['stats']['treasury']} · "
        f"**Happiness:** {state['stats']['happiness']}"
    )
    if record["responses"]:
        lines.append("")
        lines.append(f"**How to respond** (by day {record['respond_by_day']}):")
        for response in record["responses"]:
            lines.append(f"- {response['title']}")
        lines.append("")
        lines.append(
            "Submit an *event response* proposal by opening a pull request that adds a "
            "`proposals/NNNN-<slug>.json` file with `\"type\": \"event_response\"` citing "
            f"`\"event_id\": \"{record['id']}\"`. See [proposals/README.md]({repo_url}/blob/main/proposals/README.md). "
            "If no response is adopted in time, the city simply endures the aftermath."
        )
    return "\n".join(lines)


def _render_effects(effects):
    labels = {
        "treasury": "treasury ₡",
        "happiness": "happiness",
        "pollution": "pollution",
        "population": "population",
        "population_pct": "population %",
        "income_mod": "income %",
        "energy": "energy",
        "food": "food",
        "services": "services",
    }
    parts = []
    for key, value in effects.items():
        if key == "building_damage":
            parts.append("building damage " + ", ".join(f"{b} ×{n}" for b, n in value.items()))
            continue
        sign = "+" if value >= 0 else ""
        parts.append(f"{labels.get(key, key)} {sign}{value}")
    return "; ".join(parts) if parts else "none"


def render_effects(effects):
    """Public rendering of an effect dict for reports and issues."""
    return _render_effects(effects or {})
