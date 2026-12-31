"""Polars-based data profiling and data-quality reporting toolkit.

The loader, profilers, quality-validation and reporting modules are available.
``benchmark_dataset`` will be exposed here when it is merged.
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
from .profiling.schema_profiler import profile_schema
from .profiling.statistics_profiler import profile_statistics
from .profiling.type_analyzer import analyze_types
from .quality.quality_engine import run_quality_checks
from .reporting.report import export_html_report, export_json_report, render_html_report

__all__ = [
    "__version__",
    "DatasetReadError",
    "LoaderError",
    "ReaderOptionError",
    "UnsupportedFormatError",
    "analyze_types",
    "describe_source",
    "load_dataset",
    "profile_schema",
    "profile_statistics",
    "run_quality_checks",
    "export_html_report",
    "export_json_report",
    "render_html_report",
]
