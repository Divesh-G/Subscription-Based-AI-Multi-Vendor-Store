"""Read numbers from query strings and request bodies safely.

Python's float() accepts "nan", "inf" and "1e999" (which becomes inf), but the database
cannot compare a price with them, so such values must be refused with a 400 here,
not reach the query and fail with a 500.
"""
import math

from rest_framework import serializers


def number(params, name):
    """params[name] as a finite float, None if it is missing or empty; 400 'Must be a number.' otherwise."""
    value = params.get(name)
    if value in (None, ""):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        result = math.nan
    if not math.isfinite(result):
        raise serializers.ValidationError({name: "Must be a number."})
    return result


def record_id(value):
    """A database id (whole number >= 1) or None. Anything else ("abc", "1.5", -1) is None, never an error."""
    text = str(value).strip() if value is not None else ""
    return int(text) if text.isdigit() and int(text) > 0 else None
