"""Helpers shared by the profiling modules."""
from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from typing import Any

import polars as pl

Frame = pl.DataFrame | pl.LazyFrame


def json_safe(value: Any) -> Any:
    """Convert a value to something ``json.dumps(..., allow_nan=False)`` accepts.

    NaN and infinity become ``None``, temporal values become ISO 8601 strings,
    durations become seconds and bytes become hexadecimal text. Anything else, such
    as a decimal, a path or a Polars dtype, becomes ``str(value)``.
    """
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex()
    if isinstance(value, pl.Series):
        return [json_safe(item) for item in value.to_list()]
    if isinstance(value, Mapping):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return str(value)
