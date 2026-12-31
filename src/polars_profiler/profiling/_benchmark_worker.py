"""One benchmark run in its own process. Started by ``benchmark.py``."""
from __future__ import annotations

import pickle
import sys
from pathlib import Path
from time import perf_counter
from typing import Any

import psutil

from ..io.loader import load_dataset
from .schema_profiler import profile_schema
from .statistics_profiler import profile_statistics
from .type_analyzer import analyze_types


def peak_rss_bytes() -> int:
    """Return the highest resident set size this process has reached."""
    if sys.platform == "win32":
        return psutil.Process().memory_info().peak_wset
    if sys.platform.startswith("linux"):
        # ru_maxrss can include the parent process on Linux; VmHWM does not.
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) * 1024
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def measure(path: str | Path, options: dict[str, Any]) -> dict[str, Any]:
    baseline = psutil.Process().memory_info().rss
    timings = {}

    start = perf_counter()
    frame = load_dataset(path, **options)
    timings["load"] = perf_counter() - start
    peak_after_load = peak_rss_bytes()

    for stage, profile in (
        ("schema", profile_schema),
        ("statistics", profile_statistics),
        ("type_analysis", analyze_types),
    ):
        start = perf_counter()
        result = profile(frame)
        timings[stage] = perf_counter() - start
    timings["total"] = sum(timings.values())

    return {
        "dataset": result["dataset"],
        "timings": timings,
        "memory": {
            "baseline_rss": baseline,
            "peak_rss_after_load": peak_after_load,
            "peak_rss_total": peak_rss_bytes(),
        },
    }


if __name__ == "__main__":
    request = pickle.load(sys.stdin.buffer)
    try:
        outcome: Any = measure(*request)
    except Exception as error:  # sent back and raised by the parent
        outcome = error
    sys.stdout.buffer.write(pickle.dumps(outcome))
