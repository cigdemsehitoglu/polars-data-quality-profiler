"""Reproducible load/profile benchmark utilities."""
from __future__ import annotations

import os
import pickle
import platform
import statistics
import subprocess
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

import polars as pl

from ..io.loader import ReaderOptionError, describe_source

try:
    import psutil
except ImportError:  # optional: only the "dev" extra installs it
    psutil = None

WARMUP_RUNS = 1
STAGES = ("load", "schema", "statistics", "type_analysis", "total")
_PACKAGE_ROOT = Path(__file__).resolve().parents[2]


def benchmark_dataset(
    path: str | Path,
    *,
    repetitions: int = 3,
    lazy: bool = False,
    file_format: str | None = None,
    **reader_options: Any,
) -> dict[str, Any]:
    """Measure loading and profiling time, and process memory.

    Each repetition runs in a new Python process: load, ``profile_schema``,
    ``profile_statistics`` and ``analyze_types``, all with default settings. One
    extra run comes first and is discarded, so that every measured run finds the
    file in the operating system's cache. Interpreter start-up and imports are not
    timed.

    Memory is the resident set size of the whole process, because Polars allocates
    outside Python and ``tracemalloc`` cannot see it.

    With ``lazy=True``, ``load`` only builds the scan. Reading then happens again in
    each profiling stage, so compare modes by ``total``.

    ``file_format`` and ``reader_options`` are passed to ``load_dataset``, and its
    errors are raised unchanged. Needs ``psutil``.

    Reader options are sent to the new processes with ``pickle``, so each one must
    be picklable: a callable that ``load_dataset`` accepts, such as a lambda or a
    local function, raises ``ReaderOptionError`` here. A function must also be
    importable by those processes, not defined in a script or notebook.
    """
    if type(repetitions) is not int or repetitions < 1:
        raise ValueError(f"repetitions must be a positive integer, got {repetitions!r}")
    if psutil is None:
        raise ImportError("Benchmarks need psutil. Install it with: pip install psutil")
    source = describe_source(path, file_format=file_format, **reader_options)
    for name, value in reader_options.items():
        try:
            pickle.dumps(value)
        except (pickle.PicklingError, TypeError, AttributeError) as error:
            raise ReaderOptionError(
                f"Reader option {name!r} cannot be pickled: {error}. benchmark_dataset "
                "runs in separate processes, so every reader option must be picklable. "
                "Replace a lambda or local function with a function from an importable "
                "module."
            ) from error

    options = {"lazy": lazy, "file_format": file_format, **reader_options}
    runs = [_run(path, options) for _ in range(WARMUP_RUNS + repetitions)]
    runs = runs[WARMUP_RUNS:]
    return {
        "source": source,
        "dataset": runs[0]["dataset"],
        "settings": {
            "mode": "lazy" if lazy else "eager",
            "repetitions": repetitions,
            "warmup_runs": WARMUP_RUNS,
            "process_per_run": True,
        },
        "units": {"time": "seconds", "memory": "bytes"},
        "timings": {
            stage: _summary([run["timings"][stage] for run in runs]) for stage in STAGES
        },
        "memory": {
            key: _summary([run["memory"][key] for run in runs])
            for key in ("baseline_rss", "peak_rss_after_load", "peak_rss_total")
        },
        "environment": _environment(),
    }


def _summary(values: list[float]) -> dict[str, Any]:
    return {
        "median": statistics.median(values),
        "min": min(values),
        "max": max(values),
        "values": values,
    }


def _environment() -> dict[str, Any]:
    try:
        fastexcel_version = metadata.version("fastexcel")
    except metadata.PackageNotFoundError:
        fastexcel_version = None
    return {
        "python_version": platform.python_version(),
        "polars_version": pl.__version__,
        "fastexcel_version": fastexcel_version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "logical_cpus": os.cpu_count(),
        "polars_threads": pl.thread_pool_size(),
        "total_memory_bytes": psutil.virtual_memory().total,
    }


def _run(path: str | Path, options: dict[str, Any]) -> dict[str, Any]:
    search_path = [str(_PACKAGE_ROOT), os.environ.get("PYTHONPATH")]
    process = subprocess.run(
        [sys.executable, "-m", "polars_profiler.profiling._benchmark_worker"],
        input=pickle.dumps((path, options)),
        capture_output=True,
        env=os.environ | {"PYTHONPATH": os.pathsep.join(filter(None, search_path))},
    )
    if process.returncode:
        raise RuntimeError(
            f"Benchmark process failed with exit code {process.returncode}:\n"
            + process.stderr.decode(errors="replace")
        )
    outcome = pickle.loads(process.stdout)
    if isinstance(outcome, Exception):
        raise outcome
    return outcome
