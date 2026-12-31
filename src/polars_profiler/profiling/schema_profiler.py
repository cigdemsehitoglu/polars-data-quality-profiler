"""Schema and structural metadata profiler — implementation pending Aditya PR."""
from __future__ import annotations
from typing import Any
import polars as pl

Frame = pl.DataFrame | pl.LazyFrame


def profile_schema(frame: Frame) -> dict[str, Any]:
    """Return JSON-safe row/column counts, ordered names, dtype names and categories."""
    raise NotImplementedError("Schema profiler implementation is pending Aditya's pull request")
