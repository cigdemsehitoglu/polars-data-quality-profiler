"""Per-column descriptive statistics profiler — implementation pending Aditya PR."""
from __future__ import annotations
from typing import Any
import polars as pl

Frame = pl.DataFrame | pl.LazyFrame


def profile_statistics(
    frame: Frame,
    *,
    quantiles: tuple[float, ...] = (0.25, 0.50, 0.75),
    top_n: int = 10,
) -> dict[str, Any]:
    """Return the agreed JSON contract, including settings and extra column keys.

    Each column includes name, dtype, category, null_count, null_percentage,
    non_null_count, unique_count, and statistics. Null is excluded from
    unique_count; null_percentage uses all rows; top-value percentage uses
    non-null values.
    """
    raise NotImplementedError("Statistics profiler implementation is pending Aditya's pull request")
