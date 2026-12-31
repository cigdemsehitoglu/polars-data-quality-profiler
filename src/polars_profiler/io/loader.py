"""CSV, XLSX and Parquet loader interface for Aditya's profiling workstream.

The functions are intentionally not implemented in this owner handoff. Aditya's
implementation and tests should arrive through the profiling-engine PR.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import polars as pl

Frame = pl.DataFrame | pl.LazyFrame


class LoaderError(ValueError):
    """Base class for supported-format and reader-option errors."""


class UnsupportedFormatError(LoaderError):
    """Raised when the source format is unsupported or cannot be inferred."""


class ReaderOptionError(LoaderError):
    """Raised when a reader option is invalid for the selected format/mode."""


class DatasetReadError(LoaderError):
    """Raised when a supported file cannot be parsed."""


def load_dataset(
    path: str | Path,
    *,
    lazy: bool = False,
    file_format: str | None = None,
    **reader_options: Any,
) -> Frame:
    """Load a supported source without changing its values.

    Use ``file_format="csv"`` for extensionless sources such as ``adult.data``
    and ``adult.test``. If an Excel workbook has multiple sheets, the caller
    must provide ``sheet_name``; a one-sheet workbook may be selected directly.
    """
    raise NotImplementedError("Profiling loader implementation is pending Aditya's pull request")


def describe_source(
    path: str | Path,
    *,
    file_format: str | None = None,
    **reader_options: Any,
) -> dict[str, Any]:
    """Return JSON-safe source metadata without returning a DataFrame.

    For an unselected multi-sheet workbook, include ``sheet_names`` and leave
    ``sheet_name`` null. ``load_dataset`` must still raise in that case.
    """
    raise NotImplementedError("Source metadata implementation is pending Aditya's pull request")
