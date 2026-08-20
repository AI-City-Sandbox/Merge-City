"""Shared fixtures for the test suite.

`FOUNDING_STATE` is the canonical day-0 city template. Tests run against it
rather than the live `data/city.json`, which keeps the suite independent of
whatever day the repository has reached. The committed state itself is
validated separately (`test_committed_state_is_valid`).
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import run_day, validate  # noqa: E402
from engine.util import ENGINE_VERSION  # noqa: E402

FOUNDING_STATE = {
    "version": ENGINE_VERSION,
    "name": "Merge City",
    "day": 0,
    "created": "2026-01-01T00:00:00Z",
    "last_simulated": None,
    "founded": 0,
    "stats": {
        "population": 50,
        "treasury": 3000,
        "happiness": 65,
        "pollution": 15,
        "energy": 70,
        "food": 70,
        "housing": 80,
        "employment": 60,
        "services": 55,
        "jobs": 25,
        "unemployment": 20,
        "budget": {
            "services": 1, "infrastructure": 1, "economy": 1, "culture": 1, "reserve": 1,
        },
    },
    "buildings": {
        "house": 8, "farm": 2, "solar_plant": 1, "wind_turbine": 0, "factory": 1,
        "shop": 3, "park": 2, "hospital": 1, "school": 1, "police_station": 1,
        "library": 1, "road": 3, "recycling_center": 1,
    },
    "laws": [
        {
            "id": "law-founding-charter", "title": "Founding Charter", "slug": "founding-charter",
            "type": "law", "active": True, "effects": {"tax_mod": 0},
            "proposed_by": "founders", "day": 0,
        }
    ],
}


def founding_state():
    return json.loads(json.dumps(FOUNDING_STATE))


def load_state():
    with open(ROOT / "data" / "city.json", encoding="utf-8") as handle:
        return json.load(handle)


def load_config():
    with open(ROOT / "data" / "config.json", encoding="utf-8") as handle:
        return json.load(handle)


def run_days(state, days, proposals=None, events_index=None, config=None):
    """Run `days` simulations in a row. Returns (final_state, history, events_index)."""
    config = config if config is not None else load_config()
    events_index = events_index if events_index is not None else {}
    history = []
    for day in range(1, days + 1):
        state, record = run_day.run_day(day, state, config, proposals=proposals, event_index=events_index)
        history.append(record)
    return state, history, events_index


def run_days_single(state, day, config, events_index):
    """Run exactly one day; returns (state, record) for that day."""
    state, record = run_day.run_day(day, state, config, proposals=None, event_index=events_index)
    return state, record


def assert_valid_state(testcase, state):
    errors = validate.validate_state(state)
    testcase.assertEqual(errors, [], msg="state invalid: " + "; ".join(errors))


class MergeCityTestCase(unittest.TestCase):
    def setUp(self):
        self.state = founding_state()
        self.config = load_config()
