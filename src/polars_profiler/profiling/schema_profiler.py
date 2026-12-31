"""Schema and structural metadata profiler."""
from __future__ import annotations

from typing import Any

import polars as pl

from .._common import Frame, dataset_shape, dtype_category, require_frame


def profile_schema(frame: Frame) -> dict[str, Any]:
    """Return JSON-safe row/column counts, ordered column names and dtypes.

    For a LazyFrame, names and dtypes come from the schema, but the row count
    executes the query. Parquet can answer that from file metadata; a CSV scan
    has to read the file.
    """
    require_frame(frame)
    is_lazy = isinstance(frame, pl.LazyFrame)
    schema = frame.collect_schema()
    row_count = frame.select(pl.len()).collect().item() if is_lazy else frame.height
    return {
        "dataset": dataset_shape(row_count, len(schema)),
        "column_names": schema.names(),
        "columns": [
            {
                "name": name,
                "dtype": str(dtype),
                "category": dtype_category(dtype),
            }
            for name, dtype in schema.items()
        ],
    }
