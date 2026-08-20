"""Static game data: the building catalog and allowed effect keys.

Costs are in citycoins (₡). One city "day" is one simulated tick; a building's
`maintenance` is its daily upkeep and `income` its daily gross revenue before
budget multipliers (see ECONOMY.md).
"""

BUILDINGS = {
    "house": {
        "name": "House", "cost": 200, "maintenance": 2,
        "housing": 10, "energy_use": 1, "pollution": 0, "jobs": 0,
        "income": 0, "happiness": 2,
    },
    "farm": {
        "name": "Farm", "cost": 150, "maintenance": 3,
        "food": 25, "energy_use": 2, "pollution": 1, "jobs": 2,
        "income": 0, "happiness": 1,
    },
    "solar_plant": {
        "name": "Solar Plant", "cost": 500, "maintenance": 4,
        "energy": 30, "energy_use": 0, "pollution": -2, "jobs": 2,
        "income": 0, "happiness": 1,
    },
    "wind_turbine": {
        "name": "Wind Turbine", "cost": 350, "maintenance": 3,
        "energy": 20, "energy_use": 0, "pollution": -1, "jobs": 1,
        "income": 0, "happiness": 1,
    },
    "factory": {
        "name": "Factory", "cost": 400, "maintenance": 8,
        "energy_use": 6, "pollution": 5, "jobs": 8,
        "income": 90, "happiness": -2,
    },
    "shop": {
        "name": "Shop", "cost": 100, "maintenance": 2,
        "energy_use": 1, "pollution": 1, "jobs": 3,
        "income": 35, "happiness": 2,
    },
    "park": {
        "name": "Park", "cost": 80, "maintenance": 1,
        "energy_use": 0, "pollution": -3, "jobs": 1,
        "income": 0, "happiness": 4,
    },
    "hospital": {
        "name": "Hospital", "cost": 600, "maintenance": 10,
        "energy_use": 3, "pollution": 0, "jobs": 6,
        "income": 0, "happiness": 3, "services": 10,
    },
    "school": {
        "name": "School", "cost": 450, "maintenance": 8,
        "energy_use": 2, "pollution": 0, "jobs": 5,
        "income": 0, "happiness": 3, "services": 8,
    },
    "police_station": {
        "name": "Police Station", "cost": 350, "maintenance": 6,
        "energy_use": 1, "pollution": 0, "jobs": 4,
        "income": 0, "happiness": 2, "services": 6,
    },
    "library": {
        "name": "Library", "cost": 250, "maintenance": 3,
        "energy_use": 1, "pollution": 0, "jobs": 2,
        "income": 0, "happiness": 5, "services": 5,
    },
    "road": {
        "name": "Road", "cost": 60, "maintenance": 1,
        "energy_use": 0, "pollution": 2, "jobs": 1,
        "income": 12, "happiness": 1,
    },
    "recycling_center": {
        "name": "Recycling Center", "cost": 300, "maintenance": 5,
        "energy_use": 2, "pollution": -6, "jobs": 3,
        "income": 0, "happiness": 1,
    },
}

DISTRICTS = ["Old Town", "Greenfields", "Harbor", "Tech Quarter", "Market Row"]

BUDGET_CATEGORIES = ["services", "infrastructure", "economy", "culture", "reserve"]

# Modifiers a law or policy may apply (see ECONOMY.md for how each is used).
LAW_EFFECT_KEYS = (
    "tax_mod",
    "happiness_mod",
    "pollution_mod",
    "income_mod",
    "maintenance_mod",
    "energy_mod",
    "food_mod",
    "housing_mod",
    "population_mod",
    "employment_mod",
    "services_mod",
)

# Effects a random event may apply.
EVENT_EFFECT_KEYS = (
    "treasury",
    "happiness",
    "pollution",
    "population",
    "population_pct",
    "income_mod",
    "energy",
    "food",
    "services",
    "building_damage",
)

# Effects an event response may apply (on top of its fixed cost).
RESPONSE_EFFECT_KEYS = ("treasury", "happiness", "pollution", "population", "population_pct")
