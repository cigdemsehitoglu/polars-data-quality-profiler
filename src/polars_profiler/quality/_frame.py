"""Shared helpers for Polars DataFrame/LazyFrame quality checks."""
from __future__ import annotations

import polars as pl


def as_dataframe(frame: pl.DataFrame | pl.LazyFrame) -> pl.DataFrame:
    """Collect lazy input once and return an eager frame without mutating it."""
    if isinstance(frame, pl.DataFrame):
        return frame
    if isinstance(frame, pl.LazyFrame):
        return frame.collect()
    raise TypeError("frame must be a polars.DataFrame or polars.LazyFrame")


def validate_severity(severity: str) -> str:
    allowed = {"info", "warning", "error"}
    if severity not in allowed:
        raise ValueError(f"severity must be one of {sorted(allowed)}; got {severity!r}")
    return severity


def status_for(violated: bool, severity: str) -> str:
    if not violated:
        return "pass"
    return "fail" if severity == "error" else "warning"


def require_columns(frame: pl.DataFrame, columns: list[str] | tuple[str, ...]) -> None:
    missing = [name for name in columns if name not in frame.columns]
    if missing:
        raise ValueError(f"Columns not found in frame: {missing}")


def scalar_or_column_value(value, column: str):
    if isinstance(value, dict):
        return value.get(column)
    return value
