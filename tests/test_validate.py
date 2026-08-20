"""State validation and the JSON-schema subset validator."""

import json
import unittest

from engine import validate as engine_validate
from scripts import schemas
from tests.helpers import MergeCityTestCase, load_state


class TestSchemaValidator(unittest.TestCase):
    def test_type_checks(self):
        schema = {"type": "integer"}
        schemas.validate(3, schema)
        with self.assertRaises(schemas.SchemaError):
            schemas.validate("3", schema)
        with self.assertRaises(schemas.SchemaError):
            schemas.validate(True, schema)  # booleans are not integers

    def test_required_and_properties(self):
        schema = {"type": "object", "required": ["a"], "properties": {"a": {"type": "string"}}}
        schemas.validate({"a": "x"}, schema)
        with self.assertRaises(schemas.SchemaError):
            schemas.validate({}, schema)
        with self.assertRaises(schemas.SchemaError):
            schemas.validate({"a": 1}, schema)

    def test_additional_properties_false(self):
        schema = {"type": "object", "properties": {"a": {"type": "integer"}}, "additionalProperties": False}
        schemas.validate({"a": 1}, schema)
        with self.assertRaises(schemas.SchemaError):
            schemas.validate({"a": 1, "b": 2}, schema)

    def test_enum_const_pattern_bounds(self):
        schemas.validate("repair", {"enum": ["repair", "clean_up"]})
        with self.assertRaises(schemas.SchemaError):
            schemas.validate("nuke", {"enum": ["repair", "clean_up"]})
        schemas.validate(5, {"minimum": 0, "maximum": 10})
        with self.assertRaises(schemas.SchemaError):
            schemas.validate(11, {"minimum": 0, "maximum": 10})
        schemas.validate("abc-12", {"pattern": "^[a-z0-9-]{3,40}$"})
        with self.assertRaises(schemas.SchemaError):
            schemas.validate("ABC!", {"pattern": "^[a-z0-9-]{3,40}$"})

    def test_if_then_allof(self):
        schema = {
            "type": "object",
            "properties": {"type": {"enum": ["building", "law"]}},
            "if": {"properties": {"type": {"const": "building"}}},
            "then": {"required": ["building"]},
        }
        schemas.validate({"type": "building", "building": "house"}, schema)
        with self.assertRaises(schemas.SchemaError):
            schemas.validate({"type": "building"}, schema)
        schemas.validate({"type": "law"}, schema)

    def test_city_state_schema_accepts_committed_state(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parent.parent
        schema = json.loads((root / ".github" / "schemas" / "city-state.schema.json").read_text())
        schemas.validate(load_state(), schema)

    def test_proposal_schema_accepts_examples(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parent.parent
        schema = json.loads((root / ".github" / "schemas" / "proposal.schema.json").read_text())
        for name in ("example-building.json", "example-law.json", "example-budget.json", "example-event-response.json"):
            data = json.loads((root / "proposals" / "examples" / name).read_text())
            schemas.validate(data, schema)


class TestStateValidation(MergeCityTestCase):
    def test_committed_state_passes(self):
        self.assertEqual(engine_validate.validate_state(self.state), [])

    def test_out_of_range_happiness(self):
        state = json.loads(json.dumps(self.state))
        state["stats"]["happiness"] = 120
        self.assertTrue(any("happiness" in e for e in engine_validate.validate_state(state)))

    def test_negative_building_count(self):
        state = json.loads(json.dumps(self.state))
        state["buildings"]["park"] = -1
        self.assertTrue(any("park" in e for e in engine_validate.validate_state(state)))

    def test_unknown_building_type(self):
        state = json.loads(json.dumps(self.state))
        state["buildings"]["castle"] = 3
        self.assertTrue(any("castle" in e for e in engine_validate.validate_state(state)))

    def test_duplicate_law_ids(self):
        state = json.loads(json.dumps(self.state))
        state["laws"].append(dict(state["laws"][0]))
        self.assertTrue(any("duplicate" in e for e in engine_validate.validate_state(state)))

    def test_budget_cap(self):
        state = json.loads(json.dumps(self.state))
        state["stats"]["budget"] = {"economy": 4, "services": 4}
        self.assertTrue(any("cap" in e for e in engine_validate.validate_state(state)))

    def test_history_duplicate_days(self):
        history = [{"day": 1, "snapshot": self.state}, {"day": 1, "snapshot": self.state}]
        self.assertTrue(any("duplicate" in e for e in engine_validate.validate_history(history)))

    def test_events_index_key_mismatch(self):
        self.assertTrue(engine_validate.validate_events_index({"a": {"id": "b"}}))
