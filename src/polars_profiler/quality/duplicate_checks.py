"""Exact-row and configured-key duplicate checks."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import polars as pl

from .._common import json_safe
from ._frame import as_dataframe, require_columns, status_for, validate_severity


def check_duplicates(
    frame: pl.DataFrame | pl.LazyFrame,
    *,
    subset: Sequence[str] | None = None,
    severity: str = "warning",
    include_examples: bool = False,
    max_examples: int = 5,
) -> dict[str, Any]:
    """Count rows participating in duplicate groups.

    subset=None uses the full row. A subset uses only explicitly chosen
    identity columns. count includes every row in a duplicate group;
    extra_duplicate_count counts rows beyond the first occurrence.
    """
    df = as_dataframe(frame)
    severity = validate_severity(severity)
    if max_examples < 0:
        raise ValueError("max_examples must be non-negative")
    selected = list(subset) if subset is not None else None
    if selected is not None:
        if not selected:
            raise ValueError("subset must contain at least one column when provided")
        require_columns(df, selected)
        comparison = df.select(selected)
    else:
        comparison = df

    duplicate_mask = comparison.is_duplicated()
    duplicate_row_count = int(duplicate_mask.sum()) if df.height else 0
    distinct_rows = comparison.unique(keep="first").height
    extra_duplicate_count = max(0, df.height - distinct_rows)
    violated = duplicate_row_count > 0
    result: dict[str, Any] = {
        "rule_id": "duplicate_rows" if selected is None else "duplicate_keys",
        "column": None,
        "columns": selected if selected is not None else list(df.columns),
        "status": status_for(violated, severity),
        "severity": severity,
        "count": duplicate_row_count,
        "row_count": df.height,
        "details": {
            "duplicate_row_count": duplicate_row_count,
            "extra_duplicate_count": extra_duplicate_count,
            "identity_columns": selected if selected is not None else list(df.columns),
            "count_semantics": "all_rows_participating_in_duplicate_groups",
        },
        "message": f"Found {duplicate_row_count} row(s) participating in duplicate groups using {selected if selected is not None else 'all columns'}.",
    }
    if include_examples and duplicate_row_count and max_examples:
        raw_examples = df.filter(duplicate_mask).head(max_examples).to_dicts()
        result["examples"] = json_safe(raw_examples)
    return result
