"""A small JSON Schema checker for the tests (standard library only).

It reads the subset of JSON Schema draft 2020-12 the repository's schemas use:
type, const, enum, pattern, minimum, maximum, minLength, minItems, required,
properties, items, additionalProperties and minProperties.
"""
from __future__ import annotations

import re
from typing import Any


def type_ok(value: Any, name: str) -> bool:
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "null":
        return value is None
    return False


def validate(value: Any, schema: dict[str, Any], where: str, errors: list[str]) -> None:
    if not isinstance(schema, dict):
        return
    expected = schema.get("type")
    if isinstance(expected, str):
        if not type_ok(value, expected):
            errors.append(f"{where}: expected {expected}, got {type(value).__name__}")
            return
    elif isinstance(expected, list):
        if not any(type_ok(value, name) for name in expected):
            errors.append(f"{where}: expected one of {expected}, got {type(value).__name__}")
            return
    if "const" in schema and value != schema["const"]:
        errors.append(f"{where}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{where}: {value!r} not in {schema['enum']}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{where}: {value!r} does not match {schema['pattern']}")
        if isinstance(schema.get("minLength"), int) and len(value) < schema["minLength"]:
            errors.append(f"{where}: shorter than {schema['minLength']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{where}: {value} below minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{where}: {value} above maximum {schema['maximum']}")
    if isinstance(value, dict):
        for key in schema.get("required") or []:
            if key not in value:
                errors.append(f"{where}: missing required key {key!r}")
        if isinstance(schema.get("minProperties"), int) and len(value) < schema["minProperties"]:
            errors.append(f"{where}: fewer than {schema['minProperties']} properties")
        properties = schema.get("properties") or {}
        for key, sub in properties.items():
            if key in value:
                validate(value[key], sub, f"{where}.{key}", errors)
        additional = schema.get("additionalProperties")
        if isinstance(additional, dict):
            for key, item in value.items():
                if key not in properties:
                    validate(item, additional, f"{where}.{key}", errors)
    if isinstance(value, list):
        if isinstance(schema.get("minItems"), int) and len(value) < schema["minItems"]:
            errors.append(f"{where}: fewer than {schema['minItems']} items")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value[:600]):
                validate(item, item_schema, f"{where}[{index}]", errors)


def check(value: Any, schema: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    validate(value, schema, "$", errors)
    return errors
