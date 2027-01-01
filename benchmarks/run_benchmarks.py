"""Run the documented benchmarks and print the medians as a Markdown table.

    python benchmarks/run_benchmarks.py

Needs the raw UCI files, which scripts/download_datasets.py restores. Every single
measurement goes to benchmarks/benchmark_results.json.
"""
import json
from pathlib import Path

from polars_profiler import benchmark_dataset
from polars_profiler.profiling.benchmark import STAGES

ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC = "synthetic/synthetic_mixed_types.csv"
BANK = "raw/uci_bank_marketing/bank-full.csv"
ADULT = "raw/uci_adult/adult.data"
RETAIL = "raw/uci_online_retail_ii/online_retail_II.xlsx"
CASES = [
    (SYNTHETIC, {}),
    (BANK, {"separator": ";"}),
    (BANK, {"separator": ";", "lazy": True}),
    (ADULT, {"file_format": "csv", "has_header": False}),
    (ADULT, {"file_format": "csv", "has_header": False, "lazy": True}),
    (RETAIL, {"sheet_name": "Year 2009-2010"}),
    (RETAIL, {"sheet_name": "Year 2010-2011"}),
]

if __name__ == "__main__":
    results = []
    print("| File | Sheet | Mode |", " | ".join(STAGES), "| Peak memory |")
    print("|---|---|---|" + "---:|" * (len(STAGES) + 1))
    for path, options in CASES:
        result = benchmark_dataset(ROOT / "data" / path, repetitions=5, **options)
        results.append(result)
        source, mode = result["source"], result["settings"]["mode"]
        times = [f"{result['timings'][stage]['median'] * 1000:,.1f} ms" for stage in STAGES]
        memory = f"{result['memory']['peak_rss_total']['median'] / 2**20:,.0f} MiB"
        cells = [source["file_name"], source["sheet_name"] or "", mode, *times, memory]
        print("|", " | ".join(cells), "|")
    (ROOT / "benchmarks/benchmark_results.json").write_text(json.dumps(results, indent=2))
