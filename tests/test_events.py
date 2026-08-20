"""Event catalog and drawing."""

import json
import random
import unittest

from engine import catalog, events as events_module
from engine.events import (
    EVENTS, apply_event, draw_event, eligible_events, make_event_record, render_event_body,
)
from engine.event_choice import choose_event
from tests.helpers import MergeCityTestCase, load_config, load_state


class TestEventCatalog(unittest.TestCase):
    def test_catalog_is_well_formed(self):
        ids = [event["id"] for event in EVENTS]
        self.assertEqual(len(ids), len(set(ids)), "duplicate event ids")
        for event in EVENTS:
            self.assertIn("title", event)
            self.assertIn("flavor", event)
            self.assertGreater(event["weight"], 0)
            for key in event.get("effects", {}):
                self.assertIn(key, catalog.EVENT_EFFECT_KEYS, f"{event['id']}: unknown effect {key}")
            for response in event.get("responses", []):
                self.assertIn("id", response)
                self.assertIn("cost", response)
                for key in response.get("effects", {}):
                    self.assertIn(key, catalog.RESPONSE_EFFECT_KEYS, f"{event['id']}: unknown response effect {key}")

    def test_every_event_can_be_rendered_and_applied(self):
        state = load_state()
        for event in EVENTS:
            record = make_event_record(event, 7)
            body = render_event_body(record, state, "https://github.com/example/repo")
            self.assertIn(event["title"], body)
            copy = json.loads(json.dumps(state))
            apply_event(copy, event, 7, record=record)
            self.assertEqual(record["id"], f"day-7-{event['id']}")

    def test_conditions_filter_events(self):
        state = load_state()
        state["stats"]["pollution"] = 80
        eligible = eligible_events(state)
        self.assertIn("pollution_crisis", [e["id"] for e in eligible])
        state["stats"]["pollution"] = 10
        state["stats"]["population"] = state["stats"]["housing"] - 20
        eligible = eligible_events(state)
        self.assertNotIn("pollution_crisis", [e["id"] for e in eligible])
        self.assertIn("immigration_wave", [e["id"] for e in eligible])

    def test_draw_is_deterministic_for_a_given_rng(self):
        state = load_state()
        rng = random.Random(12345)
        first = draw_event(rng, state)
        rng = random.Random(12345)
        second = draw_event(rng, state)
        self.assertEqual(first["id"], second["id"])


class TestEventChoice(MergeCityTestCase):
    def test_same_state_always_chooses_same_event(self):
        picks = {choose_event(3, self.state, self.config)["id"] for _ in range(5)}
        self.assertEqual(len(picks), 1)

    def test_events_can_be_disabled(self):
        config = dict(self.config, events_enabled=False)
        self.assertIsNone(choose_event(3, self.state, config))

    def test_event_chance_one_always_fires(self):
        config = dict(self.config, event_chance=1.0)
        self.assertIsNotNone(choose_event(3, self.state, config))

    def test_event_chance_zero_never_fires(self):
        config = dict(self.config, event_chance=0.0)
        self.assertIsNone(choose_event(3, self.state, config))
