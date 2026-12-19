"""Request body validation with field-level error messages.

A schema is a dict of field name -> ``Field``. ``validate(body, schema)``
returns the cleaned values (types coerced, strings stripped, defaults
filled) or raises ``ValidationFailed`` listing *every* bad field at once, so
a client can fix a form in one round trip.

``partial=True`` (PATCH) only checks the fields that are present.
"""
import re
from dataclasses import dataclass, field

from .errors import ValidationFailed

MISSING = object()


@dataclass
class Field:
    type: type
    required: bool = False
    default: object = MISSING
    min: float = None
    max: float = None
    min_length: int = None
    max_length: int = None
    pattern: str = None
    choices: tuple = None
    nullable: bool = False
    transform: object = None  # e.g. str.upper


def _check(name: str, value, f: Field):
    if value is None:
        if f.nullable:
            return None, None
        return None, "must not be null"
    if f.type is int:
        if isinstance(value, bool) or not isinstance(value, int):
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            else:
                return None, "must be an integer"
    elif f.type is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, "must be a number"
        value = float(value)
    elif f.type is str:
        if not isinstance(value, str):
            return None, "must be a string"
        value = value.strip()
        if f.required and not value:
            return None, "must not be empty"
    elif f.type is bool:
        if not isinstance(value, bool):
            return None, "must be true or false"
    if f.transform:
        value = f.transform(value)
    if f.min is not None and value < f.min:
        return None, f"must be >= {f.min}"
    if f.max is not None and value > f.max:
        return None, f"must be <= {f.max}"
    if f.min_length is not None and len(value) < f.min_length:
        return None, f"must be at least {f.min_length} characters"
    if f.max_length is not None and len(value) > f.max_length:
        return None, f"must be at most {f.max_length} characters"
    if f.pattern and not re.fullmatch(f.pattern, value):
        return None, f"must match {f.pattern}"
    if f.choices and value not in f.choices:
        return None, f"must be one of {', '.join(map(str, f.choices))}"
    return value, None


def validate(body, schema: dict, partial: bool = False) -> dict:
    if not isinstance(body, dict):
        raise ValidationFailed("request body must be a JSON object", errors={"_body": "expected an object"})
    errors, out = {}, {}
    unknown = sorted(set(body) - set(schema))
    for name in unknown:
        errors[name] = "unknown field"
    for name, f in schema.items():
        if name not in body:
            if partial:
                continue
            if f.required:
                errors[name] = "is required"
            elif f.default is not MISSING:
                out[name] = f.default
            continue
        value, err = _check(name, body[name], f)
        if err:
            errors[name] = err
        else:
            out[name] = value
    if errors:
        raise ValidationFailed("request body is invalid", errors=errors)
    return out


def query_int(args, name: str, default: int, lo: int, hi: int) -> int:
    raw = args.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValidationFailed(f"query parameter {name} must be an integer", errors={name: "must be an integer"})
    if not lo <= value <= hi:
        raise ValidationFailed(f"query parameter {name} out of range", errors={name: f"must be between {lo} and {hi}"})
    return value
