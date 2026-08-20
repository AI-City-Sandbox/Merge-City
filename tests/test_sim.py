"""Core simulation invariants."""

import json

from engine import sim
from tests.helpers import FOUNDING_STATE, MergeCityTestCase, assert_valid_state, load_config, run_days, run_days_single


class TestSimulationInvariants(MergeCityTestCase):
    def test_committed_state_is_valid(self):
        assert_valid_state(self, self.state)

    def test_simulation_is_deterministic(self):
        first, _, _ = run_days(self.state, 5)
        second, _, _ = run_days(self.state, 5)
        self.assertEqual(first, second)

    def test_committed_history_replays_exactly(self):
        """The committed data/history.json and data/city.json must be
        reproducible from the founding state and this engine build."""
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        committed_history = json.loads((root / "data" / "history.json").read_text())
        committed_state = json.loads((root / "data" / "city.json").read_text())
        committed_state.pop("last_simulated", None)

        state = json.loads(json.dumps(FOUNDING_STATE))
        state.pop("last_simulated", None)
        config = load_config()
        events_index = {}
        for day in range(1, len(committed_history) + 1):
            state, record = run_days_single(state, day, config, events_index)
            self.assertEqual(
                json.dumps(record["snapshot"], sort_keys=True),
                json.dumps(committed_history[day - 1]["snapshot"], sort_keys=True),
                f"day {day} snapshot is not reproducible",
            )
        self.assertEqual(json.dumps(state, sort_keys=True), json.dumps(committed_state, sort_keys=True))

    def test_long_run_stays_valid_and_bounded(self):
        state, history, events_index = run_days(self.state, 120)
        assert_valid_state(self, state)
        self.assertEqual(state["day"], 120)
        self.assertEqual(len(history), 120)
        for record in history:
            stats = record["snapshot"]["stats"]
            for key in ("happiness", "pollution", "energy", "food", "services"):
                self.assertTrue(0 <= stats[key] <= 100, f"{key} out of range on day {record['day']}")
            self.assertGreaterEqual(stats["population"], 1)
            self.assertIsInstance(stats["treasury"], int)
            self.assertGreaterEqual(stats["housing"], 0)
        # events registered for every event day
        for record in history:
            if record["event"]:
                self.assertIn(record["event"]["id"], events_index)

    def test_population_never_exceeds_housing_capacity(self):
        state, history, _ = run_days(self.state, 60)
        for record in history:
            stats = record["snapshot"]["stats"]
            self.assertLessEqual(
                stats["population"], round(stats["housing"] * 1.25) + 1,
                f"population exceeded 125% of housing on day {record['day']}",
            )

    def test_employment_is_complement_of_unemployment(self):
        state, _, _ = run_days(self.state, 10)
        self.assertAlmostEqual(state["stats"]["employment"] + state["stats"]["unemployment"], 100)

    def test_housing_capacity_matches_buildings(self):
        self.assertEqual(sim.housing_capacity(self.state), 80)
        self.state["buildings"]["house"] = 12
        self.assertEqual(sim.housing_capacity(self.state), 120)

    def test_income_scales_with_workforce_utilization(self):
        ghost = json.loads(json.dumps(self.state))
        ghost["stats"]["population"] = 1
        ghost["stats"]["housing"] = 80
        state, _, _ = run_days(ghost, 3)
        # a ghost town with 1 citizen cannot sustain the full maintenance bill
        self.assertLess(state["stats"]["treasury"], ghost["stats"]["treasury"])

    def test_storm_damage_removes_buildings_and_triggers_rebuild_pressure(self):
        from engine import events as events_module
        storm = next(e for e in events_module.EVENTS if e["id"] == "storm")
        state = json.loads(json.dumps(self.state))
        state["stats"]["population"] = 80
        before_houses = state["buildings"]["house"]
        events_module.apply_event(state, storm, 1)
        self.assertEqual(state["buildings"]["house"], before_houses - 1)
        self.assertEqual(state["buildings"]["road"], 2)
        # population now exceeds housing -> emergency declared after next sim
        _, record, _ = run_days(state, 1)
        self.assertIn("HOUSING_CRISIS", record[0]["emergencies"])
