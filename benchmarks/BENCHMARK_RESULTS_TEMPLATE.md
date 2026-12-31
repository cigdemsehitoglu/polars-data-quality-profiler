# Profiling Engine Benchmark Results

Measured with `python benchmarks/run_benchmarks.py`. The script also writes every single measurement to `benchmarks/benchmark_results.json`, which is not committed.

## Environment

- Date/time: 2026-12-31 14:35 UTC
- OS/platform: macOS 27.3, arm64
- Python version: 3.12.13
- Polars version: 2.2.0 (8 threads)
- Hardware summary: Apple M2, 8 logical CPUs, 8 GiB RAM
- Optional dependency versions: fastexcel 0.22.0

## Method

- **Operation measured:** `load_dataset`, `profile_schema`, `profile_statistics` and `analyze_types`, one after the other with default settings. Each is timed separately, and the total is their sum.
- **Eager or lazy:** both for CSV; Excel is eager only.
- **Warm-up runs:** 1, discarded. It puts the file in the operating system's cache.
- **Measured repetitions:** 5, each in a new Python process.
- **Timing:** `time.perf_counter`, in milliseconds here and in seconds in the JSON. Interpreter start-up and imports are not included.
- **Memory:** the highest resident set size of the whole process, in MiB here and in bytes in the JSON. About 52 MiB of it is Python, Polars and the profiler before any data is loaded.
- **Reader options:** none for the synthetic file; `separator=";"` for Bank; `file_format="csv", has_header=False` for Adult; `sheet_name` for Online Retail II.
- **Known limitations:** one laptop, which was not isolated from other work. Because each process is new, the first query in each includes Polars' own start-up cost. Reading from a cold disk was not measured.

## Results

Times and memory are medians of the five repetitions, except min–max.

| Dataset/file | File size | Rows | Columns | Mode | Median runtime | Min–max runtime | Peak memory | Notes |
|---|---:|---:|---:|---|---:|---:|---:|---|
| synthetic_mixed_types.csv | 127 B | 5 | 4 | eager | 14.6 ms | 14.4–15.2 ms | 87 MiB | |
| bank-full.csv | 4.6 MB | 45,211 | 17 | eager | 59.9 ms | 58.0–61.3 ms | 118 MiB | |
| bank-full.csv | 4.6 MB | 45,211 | 17 | lazy | 63.8 ms | 62.9–65.1 ms | 119 MiB | |
| adult.data | 4.0 MB | 32,562 | 15 | eager | 60.9 ms | 59.8–62.5 ms | 128 MiB | Includes the blank last row |
| adult.data | 4.0 MB | 32,562 | 15 | lazy | 58.9 ms | 58.0–61.0 ms | 130 MiB | Includes the blank last row |
| online_retail_II.xlsx (Year 2009-2010) | 45.6 MB | 525,461 | 8 | eager | 1,376.0 ms | 1,372.6–1,386.3 ms | 526 MiB | File size covers both sheets |
| online_retail_II.xlsx (Year 2010-2011) | 45.6 MB | 541,910 | 8 | eager | 1,430.4 ms | 1,406.8–1,625.6 ms | 535 MiB | File size covers both sheets |

### Median time per stage

| Dataset/file | Mode | Load | Schema | Statistics | Type analysis | Peak memory after load |
|---|---|---:|---:|---:|---:|---:|
| synthetic_mixed_types.csv | eager | 2.1 ms | 0.1 ms | 4.8 ms | 7.5 ms | 67 MiB |
| bank-full.csv | eager | 7.5 ms | 0.1 ms | 34.3 ms | 17.8 ms | 83 MiB |
| bank-full.csv | lazy | 1.1 ms | 1.1 ms | 37.2 ms | 24.3 ms | 60 MiB |
| adult.data | eager | 6.0 ms | 0.1 ms | 27.7 ms | 26.4 ms | 82 MiB |
| adult.data | lazy | 1.1 ms | 1.2 ms | 25.4 ms | 31.1 ms | 60 MiB |
| online_retail_II.xlsx (Year 2009-2010) | eager | 1,321.4 ms | 0.0 ms | 38.0 ms | 20.5 ms | 466 MiB |
| online_retail_II.xlsx (Year 2010-2011) | eager | 1,370.1 ms | 0.0 ms | 39.3 ms | 21.0 ms | 477 MiB |

## Interpretation

- **Loading dominates for Excel.** It takes about 96% of the median total and most of the peak memory.
- **Profiling dominates for the CSV files.** Loading Bank or Adult takes 6–8 ms of a total around 60 ms.
- **Lazy mode did not clearly help when running the full profile on these CSV files.** It was about 7% slower on Bank, and on Adult the difference is within the noise. Peak memory was nearly the same. The small lazy load time only covers building the scan; the file is read again in each profiling stage.
- **The synthetic row shows the fixed cost.** Five rows still take 15 ms, so that much of each total does not depend on the data.
- **Expect variation.** The run just before this one was within 4% of these medians. An earlier one, while the laptop was busy, gave up to 100 ms for the CSV files.
- **Not covered:** files larger than memory, and Parquet, because no Parquet dataset is supplied.
