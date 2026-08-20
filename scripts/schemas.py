"""A small JSON Schema validator for the subset of draft-07 used in this repo.

Standard-library only, so workflows never need to install packages. It
supports: type (single or list), required, properties, additionalProperties
(bool or schema), items, enum, const, pattern, minimum, maximum, allOf,
if/then, and format (ignored).
"""

import re


class SchemaError(Exception):
    def __init__(self, message, path):
        super().__init__(message)
        self.path = path


def _type_name(value):
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    if value is None:
        return "null"
    return type(value).__name__


def _matches_type(value, expected):
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "null":
        return value is None
    return False


def _validate(instance, schema, path):
    if not isinstance(schema, dict):
        return

    if "type" in schema:
        expected = schema["type"]
        expected_types = expected if isinstance(expected, list) else [expected]
        if not any(_matches_type(instance, t) for t in expected_types):
            raise SchemaError(f"{path}: expected {expected}, got {_type_name(instance)}", path)

    if "enum" in schema and instance not in schema["enum"]:
        raise SchemaError(f"{path}: value {instance!r} not in enum {schema['enum']}", path)

    if "const" in schema and instance != schema["const"]:
        raise SchemaError(f"{path}: expected const {schema['const']!r}, got {instance!r}", path)

    if isinstance(instance, str):
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            raise SchemaError(f"{path}: {instance!r} does not match pattern {schema['pattern']!r}", path)

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            raise SchemaError(f"{path}: {instance} is below minimum {schema['minimum']}", path)
        if "maximum" in schema and instance > schema["maximum"]:
            raise SchemaError(f"{path}: {instance} is above maximum {schema['maximum']}", path)

    if isinstance(instance, dict):
        if "required" in schema:
            for key in schema["required"]:
                if key not in instance:
                    raise SchemaError(f"{path}: missing required key {key!r}", path)
        if "properties" in schema:
            for key, subschema in schema["properties"].items():
                if key in instance:
                    _validate(instance[key], subschema, f"{path}.{key}")
        if "additionalProperties" in schema and schema["additionalProperties"] is False:
            allowed = set(schema.get("properties", {}).keys())
            for key in instance:
                if key not in allowed:
                    raise SchemaError(f"{path}: unexpected key {key!r}", path)
        if isinstance(schema.get("additionalProperties"), dict):
            allowed = set(schema.get("properties", {}).keys())
            for key, value in instance.items():
                if key not in allowed:
                    _validate(value, schema["additionalProperties"], f"{path}.{key}")

    if isinstance(instance, list):
        if "items" in schema and isinstance(schema["items"], dict):
            for index, item in enumerate(instance):
                _validate(item, schema["items"], f"{path}[{index}]")

    if "allOf" in schema:
        for subschema in schema["allOf"]:
            _validate(instance, subschema, path)

    if "if" in schema:
        try:
            _validate(instance, schema["if"], path)
        except SchemaError:
            pass
        else:
            if "then" in schema:
                _validate(instance, schema["then"], path)


def validate(instance, schema):
    """Validate an instance against a schema. Raises SchemaError on failure."""
    _validate(instance, schema, "$")
