"""End-to-end day runs: determinism, ordering, event registration."""

import json
import unittest

from engine import run_day
from tests.helpers import MergeCityTestCase, assert_valid_state


class TestRunDay(MergeCityTestCase):
    def test_run_day_returns_valid_state_and_record(self):
        post, record = run_day.run_day(1, self.state, self.config)
        assert_valid_state(self, post)
        self.assertEqual(post["day"], 1)
        self.assertIn("snapshot", record)
        self.assertIn("treasury_delta", record)
        self.assertIn("day", record)

    def test_run_day_does_not_mutate_input_state(self):
        before = json.loads(json.dumps(self.state))
        post, _ = run_day.run_day(1, self.state, self.config)
        self.assertEqual(self.state, before)
        self.assertNotEqual(post["day"], before["day"])

    def test_proposals_apply_in_stable_order(self):
        proposals = [
            {"type": "law", "title": "A law", "slug": "a-law", "effects": {"tax_mod": 1},
             "proposed_by": "ada", "_file": "law.json"},
            {"type": "building", "title": "A house", "slug": "a-house", "building": "house",
             "units": 1, "proposed_by": "ada", "_file": "house.json"},
            {"type": "budget", "title": "A budget", "slug": "a-budget",
             "budget": {"services": 1, "infrastructure": 1, "economy": 2, "culture": 1, "reserve": 0},
             "proposed_by": "ada", "_file": "budget.json"},
        ]
        post, record = run_day.run_day(1, self.state, self.config, proposals=proposals)
        applied_types = [item["type"] for item in record["proposals"] if "errors" not in item]
        self.assertEqual(applied_types, ["building", "law", "budget"])
        self.assertEqual(post["buildings"]["house"], 9)

    def test_invalid_proposals_are_skipped_and_reported(self):
        bad = [
            {"type": "coup", "title": "Seize power", "slug": "seize-power", "proposed_by": "ada", "_file": "coup.json"},
            {"type": "building", "title": "Castle", "slug": "castle", "building": "castle",
             "units": 1, "proposed_by": "ada", "_file": "castle.json"},
        ]
        post, record = run_day.run_day(1, self.state, self.config, proposals=bad)
        self.assertEqual([item["errors"] for item in record["proposals"] if "errors" in item].__len__(), 2)
        assert_valid_state(self, post)

    def test_event_response_can_only_resolve_once(self):
        from engine.events import EVENTS, make_event_record
        storm = next(e for e in EVENTS if e["id"] == "storm")
        record = make_event_record(storm, 5)
        event_index = {record["id"]: record}
        response = {
            "type": "event_response", "title": "Fix the storm", "slug": "fix-the-storm",
            "event_id": record["id"], "response": "repair", "cost": 250,
            "proposed_by": "ada", "_file": "response.json",
        }
        _, first = run_day.run_day(6, self.state, self.config, proposals=[response], event_index=event_index)
        self.assertEqual(first["proposals"][0]["type"], "event_response")
        _, second = run_day.run_day(7, self.state, self.config, proposals=[response], event_index=event_index)
        self.assertTrue(second["proposals"][0]["errors"])

    def test_full_day_pipeline_is_reproducible(self):
        one, history_one, _ = self._pipeline(30)
        two, history_two, _ = self._pipeline(30)
        self.assertEqual(one, two)
        self.assertEqual([r["snapshot"] for r in history_one], [r["snapshot"] for r in history_two])

    def _pipeline(self, days):
        state = json.loads(json.dumps(self.state))
        events_index = {}
        history = []
        for day in range(1, days + 1):
            state, record = run_day.run_day(day, state, self.config, proposals=None, event_index=events_index)
            history.append(record)
        return state, history, events_index
