"""The city day simulation.

One `simulate_day(state, day, event)` call advances the city by exactly one
day: production → expenses → income → population drift → budget modifiers →
event → policy modifiers. Everything is computed deterministically from the
pre-day state, the day number, and the event; there is no I/O here (the
workflow script loads/saves state around this function).

Economy (see ECONOMY.md for the full explanation):
  * Treasury = building income × budget multiplier + taxes − maintenance −
    public services. Public services cost more when the services stock is
    below 100: an under-served city is expensive to run.
  * Population is bounded by housing capacity (the Founding Charter forbids
    homelessness): people migrate in when there is housing, food and jobs,
    and out when the city is overcrowded or miserable.
  * Energy and food stocks drift toward supply − demand; demand grows with
    population, so a growing city must keep building generation.
"""

from . import catalog, util
from .util import clamp, drift


def building_counts(state):
    return {building: state["buildings"].get(building, 0) for building in catalog.BUILDINGS}


def per_capita_use(population):
    """Daily consumption per citizen. Grows slowly with city size."""
    return 0.05 + population / 200.0


def net_rates(state):
    """Compute the city's daily net flow for each resource.

    A net rate of +12 means the stock is well supplied (flow in > use out);
    negative means the stock drains. The +25 base represents imports and
    subsistence production, which is what lets a fresh city survive its
    first days.
    """
    counts = building_counts(state)
    stats = state["stats"]
    total = {key: 0 for key in ("energy", "food", "pollution", "services", "jobs", "income", "maintenance", "happiness")}
    for building, data in catalog.BUILDINGS.items():
        count = counts[building]
        for key in ("energy", "food", "pollution", "services", "jobs", "income", "maintenance", "happiness"):
            total[key] += count * data.get(key, 0)
    for building, data in catalog.BUILDINGS.items():
        total["energy"] -= counts[building] * data.get("energy_use", 0)

    population = stats["population"]
    use = per_capita_use(population)
    total["energy"] += 25 - population * use
    total["food"] += 25 - population * use
    total["services"] += 25 - population * (0.5 + population / 250.0)

    budget = stats.get("budget", catalog.BUDGET_CATEGORIES)
    return {
        "energy": round(total["energy"], 2),
        "food": round(total["food"], 2),
        "pollution": round(total["pollution"], 2),
        "services": round(total["services"], 2),
        "jobs": total["jobs"],
        "income": total["income"],
        "maintenance": total["maintenance"],
        "happiness": total["happiness"],
        "budget": budget,
    }


def policy_modifiers(state):
    """Aggregate active laws/policies into one modifier per effect key."""
    modifiers = {key: 0 for key in catalog.LAW_EFFECT_KEYS}
    for law in state.get("laws", []):
        if not law.get("active", True):
            continue
        effects = law.get("effects", {})
        for key, value in effects.items():
            if key in modifiers:
                modifiers[key] += value
    return modifiers


def housing_capacity(state):
    return sum(count * catalog.BUILDINGS[b].get("housing", 0) for b, count in building_counts(state).items())


def simulate_day(state, day, event=None, event_record_arg=None):
    """Advance `state` by one day. Returns a log record for history.json."""
    stats = state["stats"]
    modifiers = policy_modifiers(state)
    rates = net_rates(state)

    # --- Production: flow resources drift toward their supply/demand balance.
    flow_modifiers = {
        "energy": modifiers["energy_mod"],
        "food": modifiers["food_mod"],
        "services": modifiers["services_mod"],
    }
    for key, base in (("energy", 60), ("food", 60), ("services", 60)):
        target = base + rates[key] * (1 + flow_modifiers[key] / 100) * 3
        stats[key] = clamp(round(drift(stats[key], clamp(target, 0, 100), 0.25)), 0, 100)
    # --- Pollution accumulates from net emissions.
    pollution_target = clamp((15 + rates["pollution"]) * (1 + modifiers["pollution_mod"] / 100), 0, 100)
    stats["pollution"] = clamp(round(drift(stats["pollution"], pollution_target, 0.2)), 0, 100)

    # --- Treasury: income, expenses, maintenance, and budget multipliers.
    income_modifier = 1 + (modifiers["income_mod"] + stats.get("_event_income_mod", 0)) / 100
    budget_multiplier = 1.0
    for name in ("services", "infrastructure", "economy", "culture"):
        if name in rates["budget"]:
            budget_multiplier += 0.05 * rates["budget"][name]
    utilization = min(rates["jobs"], stats["population"]) / max(rates["jobs"], 1)
    gross_income = rates["income"] * utilization * income_modifier * budget_multiplier
    maintenance = rates["maintenance"] * (1 + modifiers["maintenance_mod"] / 100)
    tax_revenue = 0.75 * stats["population"] * (1 + modifiers["tax_mod"] / 100)
    coverage_gap = max(0, 100 - stats["services"])
    public_service_cost = (0.5 * stats["population"] + 0.02 * coverage_gap * stats["population"]) * (
        1 + modifiers["services_mod"] / 100
    )
    treasury_delta = gross_income + tax_revenue - maintenance - public_service_cost
    if "reserve" in rates["budget"]:
        savings = 0.25 * max(0, treasury_delta) * rates["budget"]["reserve"]
        treasury_delta -= savings
    stats["treasury"] = int(stats["treasury"] + round(treasury_delta))

    # --- Employment and jobs.
    jobs = max(0, round(rates["jobs"] * (1 + modifiers["employment_mod"] / 100)))
    stats["jobs"] = jobs
    stats["unemployment"] = clamp(
        round(drift(stats["unemployment"], _target_unemployment(stats["population"], jobs), 0.3)),
        0, 100,
    )
    stats["employment"] = clamp(100 - stats["unemployment"], 0, 100)

    # --- Buildings update housing capacity, then population drifts.
    stats["housing"] = max(0, round(housing_capacity(state) * (1 + modifiers["housing_mod"] / 100)))
    housing = stats["housing"]
    pressure = (housing - stats["population"]) / 10.0
    pressure += 0.02 * (stats["food"] - 50)
    pressure += 0.02 * (50 - stats["unemployment"])
    pressure += 0.02 * (stats["happiness"] - 50)
    pressure *= 1 + modifiers["population_mod"] / 100
    growth = round(clamp(pressure, -5, 5))
    gap = housing - stats["population"]
    if growth > 0:
        growth = min(growth, max(gap, 0))
    if stats["population"] > housing:
        growth = min(growth, -1)  # overcrowded: steady emigration until back to capacity
    hard_cap = round(housing * 1.25)
    if housing > 0 and stats["population"] + growth > hard_cap:
        growth = hard_cap - stats["population"]
    stats["population"] = max(1, stats["population"] + growth)

    # --- Happiness: quality of life, then employment and environment drags.
    housing_index = clamp(stats["housing"] - stats["population"] + 30, 0, 100)
    happiness_target = 0.3 * housing_index + 0.4 * stats["food"] + 0.3 * stats["services"]
    happiness_target += 0.2 * stats["happiness"] + 0.2 * (100 - stats["pollution"]) + 0.1 * (100 - stats["unemployment"])
    happiness_target = clamp(happiness_target / 1.5, 0, 100)
    happiness_target = clamp(happiness_target + modifiers["happiness_mod"] + rates["happiness"] * 0.02, 0, 100)
    stats["happiness"] = clamp(round(drift(stats["happiness"], happiness_target, 0.25)), 0, 100)

    # --- The day's event, if any.
    event_record = None
    if event:
        from . import events as events_module
        event_record = events_module.apply_event(state, event, day, record=event_record_arg)
        stats["happiness"] = clamp(round(stats["happiness"]), 0, 100)
        stats["pollution"] = clamp(round(stats["pollution"]), 0, 100)
    if "_event_income_mod" in stats:
        del stats["_event_income_mod"]

    # --- Emergency conditions (an event may have broken a critical stat).
    emergencies = _emergencies(state)

    # --- History record: the full post-day snapshot, trimmed of transients.
    snapshot = util.load_state_copy(state)
    snapshot.pop("last_simulated", None)
    snapshot["stats"] = {key: value for key, value in snapshot["stats"].items() if not key.startswith("_")}
    return {
        "day": day,
        "event": event_record,
        "emergencies": emergencies,
        "treasury_delta": int(round(treasury_delta)),
        "snapshot": snapshot,
    }


def _target_unemployment(population, jobs):
    if population == 0:
        return 15
    ratio = jobs / population
    if ratio < 0.3:
        return 60
    if ratio < 0.5:
        return 40
    if ratio < 0.7:
        return 25
    if ratio < 0.9:
        return 15
    return 10


def _emergencies(state):
    stats = state["stats"]
    emergencies = []
    if stats["treasury"] < -1000:
        emergencies.append("BANKRUPTCY")
    elif stats["treasury"] < 0:
        emergencies.append("DEBT")
    if stats["happiness"] <= 10:
        emergencies.append("MASS_EXODUS")
    if stats["energy"] <= 10:
        emergencies.append("ENERGY_CRISIS")
    if stats["food"] <= 10:
        emergencies.append("FOOD_CRISIS")
    if stats["population"] > stats["housing"]:
        emergencies.append("HOUSING_CRISIS")
    if stats["pollution"] >= 90:
        emergencies.append("POLLUTION_CRISIS")
    return emergencies
