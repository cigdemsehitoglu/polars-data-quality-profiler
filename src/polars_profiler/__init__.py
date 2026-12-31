"""Polars-based data profiling and data-quality reporting toolkit.

The loader, quality-validation and reporting modules are available. The profilers
will be exposed here when they are merged.
"""

__version__ = "0.1.0"

from .io.loader import (
    DatasetReadError,
    LoaderError,
    ReaderOptionError,
    UnsupportedFormatError,
    describe_source,
    load_dataset,
)
from .quality.quality_engine import run_quality_checks
from .reporting.report import export_html_report, export_json_report, render_html_report

__all__ = [
    "__version__",
    "DatasetReadError",
    "LoaderError",
    "ReaderOptionError",
    "UnsupportedFormatError",
    "describe_source",
    "load_dataset",
    "run_quality_checks",
    "export_html_report",
    "export_json_report",
    "render_html_report",
]
