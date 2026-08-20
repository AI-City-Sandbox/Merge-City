"""Proposal validation and application."""

import json
import unittest

from engine.apply import apply_proposal, validate_proposal
from tests.helpers import MergeCityTestCase, assert_valid_state


def proposal(**overrides):
    base = {"type": "building", "title": "Two more houses", "slug": "two-more-houses",
            "building": "house", "units": 2, "proposed_by": "ada"}
    base.update(overrides)
    return base


class TestValidateProposal(unittest.TestCase):
    def test_valid_building(self):
        self.assertEqual(validate_proposal(proposal()), [])

    def test_unknown_type(self):
        self.assertTrue(any("type" in e for e in validate_proposal(proposal(type="coup"))))

    def test_bad_slug(self):
        self.assertTrue(any("slug" in e for e in validate_proposal(proposal(slug="NOT VALID"))))

    def test_unknown_building(self):
        self.assertTrue(any("building" in e for e in validate_proposal(proposal(building="castle"))))

    def test_units_bounds(self):
        self.assertTrue(validate_proposal(proposal(units=0)))
        self.assertTrue(validate_proposal(proposal(units=-2)))
        self.assertTrue(validate_proposal(proposal(units="many")))

    def test_law_effect_keys_and_types(self):
        good = proposal(type="law", effects={"tax_mod": 5}, law_type="law")
        self.assertEqual(validate_proposal(good), [])
        self.assertTrue(validate_proposal(proposal(type="law", effects={"money": 5})))
        self.assertTrue(validate_proposal(proposal(type="law", effects={"tax_mod": "lots"})))
        self.assertTrue(validate_proposal(proposal(type="law")))

    FULL = {"services": 1, "infrastructure": 1, "economy": 1, "culture": 1, "reserve": 1}

    def test_budget_cap_and_range(self):
        good = proposal(type="budget", budget=dict(self.FULL))
        self.assertEqual(validate_proposal(good), [])
        self.assertTrue(validate_proposal(proposal(type="budget", budget={**self.FULL, "economy": 9})))
        self.assertTrue(validate_proposal(proposal(type="budget", budget={**self.FULL, "everything": 2})))
        self.assertTrue(validate_proposal(proposal(type="budget", budget={**self.FULL, "services": 4, "economy": 4})))
        self.assertTrue(validate_proposal(proposal(type="budget", budget={"economy": 2})))  # incomplete

    def test_event_response(self):
        good = proposal(type="event_response", event_id="day-9-storm", response="repair", cost=250)
        self.assertEqual(validate_proposal(good), [])
        self.assertTrue(validate_proposal(proposal(type="event_response", event_id="storm", response="repair", cost=250)))
        self.assertTrue(validate_proposal(proposal(type="event_response", event_id="day-9-storm", response="nuke", cost=250)))
        self.assertTrue(validate_proposal(proposal(type="event_response", event_id="day-9-storm", response="repair", cost=-5)))

    def test_repeal(self):
        good = proposal(type="repeal", law_id="law-clean-air-act")
        self.assertEqual(validate_proposal(good), [])
        self.assertTrue(validate_proposal(proposal(type="repeal")))
        self.assertTrue(validate_proposal(proposal(type="repeal", law_id="")))


class TestApplyProposal(MergeCityTestCase):
    def test_building_charges_treasury(self):
        state = json.loads(json.dumps(self.state))
        record, errors = apply_proposal(state, proposal(), {}, self.config)
        self.assertEqual(errors, [])
        self.assertEqual(record["units"], 2)
        self.assertEqual(state["stats"]["treasury"], 3000 - 400)
        self.assertEqual(state["buildings"]["house"], 10)

    def test_unaffordable_building_defers(self):
        state = json.loads(json.dumps(self.state))
        state["stats"]["treasury"] = 100
        record, errors = apply_proposal(state, proposal(), {}, self.config)
        self.assertIsNone(record)
        self.assertTrue(any("treasury" in e for e in errors))
        self.assertEqual(state["buildings"]["house"], 8)

    def test_construction_capped_at_three_per_day(self):
        state = json.loads(json.dumps(self.state))
        record, errors = apply_proposal(state, proposal(units=99), {}, self.config)
        self.assertEqual(errors, [])
        self.assertEqual(record["units"], 3)
        self.assertEqual(state["buildings"]["house"], 11)

    def test_law_effects_are_clamped(self):
        state = json.loads(json.dumps(self.state))
        record, errors = apply_proposal(
            state, proposal(type="law", effects={"tax_mod": 999, "pollution_mod": -999}), {}, self.config,
        )
        self.assertEqual(errors, [])
        law = state["laws"][-1]
        self.assertEqual(law["effects"]["tax_mod"], 10)
        self.assertEqual(law["effects"]["pollution_mod"], -25)

    FULL = {"services": 1, "infrastructure": 1, "economy": 1, "culture": 1, "reserve": 1}

    def test_budget_is_enforced(self):
        state = json.loads(json.dumps(self.state))
        record, errors = apply_proposal(
            state, proposal(type="budget", budget={**self.FULL, "economy": 4, "services": 4}), {}, self.config,
        )
        self.assertIsNone(record)
        self.assertTrue(any("cap" in e for e in errors))

    def test_budget_replaces_previous_budget(self):
        state = json.loads(json.dumps(self.state))
        record, errors = apply_proposal(
            state, proposal(type="budget", budget={**self.FULL, "economy": 2, "reserve": 0}), {}, self.config,
        )
        self.assertEqual(errors, [])
        self.assertEqual(state["stats"]["budget"], {"services": 1, "infrastructure": 1, "economy": 2, "culture": 1, "reserve": 0})

    def test_event_response_resolves_event(self):
        state = json.loads(json.dumps(self.state))
        from engine.events import make_event_record, EVENTS
        storm = next(e for e in EVENTS if e["id"] == "storm")
        record = make_event_record(storm, 9)
        event_index = {record["id"]: record}
        response = proposal(type="event_response", event_id=record["id"], response="repair", cost=250)
        response["_day"] = 10
        applied, errors = apply_proposal(state, response, event_index, self.config)
        self.assertEqual(errors, [])
        self.assertEqual(applied["type"], "event_response")
        self.assertEqual(record["resolved"], 10)
        self.assertEqual(state["buildings"]["road"], 4)  # 3 + repaired 1
        # second response is rejected: already resolved
        again, errors2 = apply_proposal(state, response, event_index, self.config)
        self.assertIsNone(again)
        self.assertTrue(any("already resolved" in e for e in errors2))

    def test_event_response_after_deadline_is_rejected(self):
        state = json.loads(json.dumps(self.state))
        from engine.events import make_event_record, EVENTS
        storm = next(e for e in EVENTS if e["id"] == "storm")
        record = make_event_record(storm, 9)
        event_index = {record["id"]: record}
        response = proposal(type="event_response", event_id=record["id"], response="repair", cost=250)
        response["_day"] = 12  # respond_by_day is 11
        applied, errors = apply_proposal(state, response, event_index, self.config)
        self.assertIsNone(applied)
        self.assertTrue(any("closed" in e for e in errors))

    def test_applied_proposals_keep_state_valid(self):
        state = json.loads(json.dumps(self.state))
        laws = proposal(type="law", effects={"tax_mod": 2, "happiness_mod": 1})
        _, _ = apply_proposal(state, laws, {}, self.config)
        assert_valid_state(self, state)

    def test_law_ids_are_deterministic(self):
        first = json.loads(json.dumps(self.state))
        second = json.loads(json.dumps(self.state))
        law = proposal(type="law", effects={"tax_mod": 3})
        _, _ = apply_proposal(first, law, {}, self.config)
        _, _ = apply_proposal(second, law, {}, self.config)
        self.assertEqual(first["laws"][-1]["id"], second["laws"][-1]["id"])
        self.assertEqual(first["laws"][-1]["id"], "law-" + law["slug"])

    def test_duplicate_law_slugs_get_distinct_deterministic_ids(self):
        state = json.loads(json.dumps(self.state))
        law = proposal(type="law", effects={"tax_mod": 1})
        _, _ = apply_proposal(state, law, {}, self.config)
        _, _ = apply_proposal(state, law, {}, self.config)
        ids = [entry["id"] for entry in state["laws"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("law-" + law["slug"] + "-2", ids)

    def test_repeal_deactivates_law(self):
        state = json.loads(json.dumps(self.state))
        law = proposal(type="law", effects={"tax_mod": 5}, slug="clean-air-act")
        _, _ = apply_proposal(state, law, {}, self.config)
        law_id = state["laws"][-1]["id"]
        record, errors = apply_proposal(
            state, proposal(type="repeal", law_id=law_id), {}, self.config,
        )
        self.assertEqual(errors, [])
        self.assertEqual(record["type"], "repeal")
        self.assertFalse(state["laws"][-1]["active"])

    def test_repeal_rejects_missing_or_inactive_law(self):
        state = json.loads(json.dumps(self.state))
        record, errors = apply_proposal(
            state, proposal(type="repeal", law_id="law-no-such-law"), {}, self.config,
        )
        self.assertIsNone(record)
        self.assertTrue(any("no law" in e for e in errors))
        _, _ = apply_proposal(
            state, proposal(type="law", effects={"tax_mod": 1}), {}, self.config,
        )
        law_id = state["laws"][-1]["id"]
        _, _ = apply_proposal(state, proposal(type="repeal", law_id=law_id), {}, self.config)
        again, errors2 = apply_proposal(state, proposal(type="repeal", law_id=law_id), {}, self.config)
        self.assertIsNone(again)
        self.assertTrue(any("already repealed" in e for e in errors2))
