"""Polars-based data profiling and data-quality reporting toolkit.

The quality-validation and reporting modules are available in this starter
release. Profiling-engine entry points will be exposed after Aditya's
implementation is reviewed and merged.
"""

__version__ = "0.1.0"

from .quality.quality_engine import run_quality_checks
from .reporting.report import export_html_report, export_json_report, render_html_report

__all__ = [
    "__version__",
    "run_quality_checks",
    "export_html_report",
    "export_json_report",
    "render_html_report",
]
