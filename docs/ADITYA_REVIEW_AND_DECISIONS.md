# Aditya Review and Decisions

**Purpose:** record the review of Aditya's profiling design, accepted decisions, integration adjustments, and the rationale for each change. This is a collaboration record, not a negative code review.

**Review basis:** the supplied collaboration ZIP, `PROFILING_ENGINE_NOTES.md`, `sample_profile_output.json`, starter Python modules/tests, and Aditya's 31 December 2026 email. The completed profiling implementation described in the email was not present in this ZIP; the supplied Python files were `NotImplementedError` skeletons. The implementation itself must therefore be reviewed from Aditya's PR.

## 1. Files reviewed

| File | Contents | Review status |
|---|---|---|
| `PROFILING_ENGINE_NOTES.md` | Loader behavior, public APIs, result schemas, reader defaults, type-analysis approach, limitations | Design reviewed; API references and decisions aligned |
| `sample_profile_output.json` | Source metadata, schema, statistics, and type-analysis example | Envelope keys aligned to shared contract; sample remains illustrative |
| `aditya_deliverables/src/...` | Loader and profiler modules | Skeletons only; moved into canonical `src/polars_profiler/` and signatures aligned |
| `aditya_deliverables/tests/...` | Profiling test placeholders | Moved into `tests/profiling/`; implementation remains Aditya's task |
| `BENCHMARK_RESULTS_TEMPLATE.md` | Blank benchmark template | Moved into root `benchmarks/`; no measurements invented |

## 2. Accepted proposals and reasons

### 2.1 `category`, `non_null_count`, and `settings` — accepted

**What changed:** these fields are part of the shared contract. Original fields (`name`, `dtype`, `null_count`, `null_percentage`, `unique_count`, `statistics`) remain required.

**Why:** `category` gives the downstream quality/reporting layer a stable dtype grouping; `non_null_count` supplies a useful denominator; `settings` records effective quantiles and top-N behavior for reproducibility.

**Required semantics:**
- Categories: `numeric`, `text`, `boolean`, `temporal`, `nested`, `null`, `other`.
- `non_null_count = row_count - null_count`.
- `null_percentage` uses all rows as denominator.
- `top_values[].percentage` uses non-null values as denominator.
- Null is excluded from `unique_count`.
- Percentages use 0–100; empty denominators return null, not NaN/Infinity.

### 2.2 Explicit `file_format` — accepted

**What changed:** `file_format=None` appears in `load_dataset`, `describe_source`, and `benchmark_dataset` signatures.

**Why:** Adult sources have no `.csv` extension. Explicit selection is safer than guessing and lets benchmark runs use the same parsing configuration as normal loads.

### 2.3 Multi-sheet Excel — accepted

**What changed:** `load_dataset` requires `sheet_name` when a workbook has multiple sheets. `describe_source` may list sheet names when none is selected. A one-sheet workbook may be selected automatically.

**Why:** silently choosing the first sheet could profile the wrong period and produce a misleading report.

### 2.4 Adult blank row and missing marker — accepted

**What changed:** keep the trailing all-null row when it is produced by the agreed Polars reader behavior. Document the marker as `?`, commonly represented with leading whitespace (`" ?"`) in raw rows, and use trim-only comparison if configured.

**Why:** preserving the original source is a core integrity rule. A temporary trimmed value may be used for comparison, but the DataFrame and raw file must remain unchanged.

### 2.5 Online Retail II invoice field — accepted

**What changed:** quality rules use the actual workbook header `Invoice`. The loader preserves it as a string, including identifiers beginning with `C`.

**Why:** Aditya's inspection identified `Invoice` as the literal header in the supplied workbook. UCI's descriptive variable label uses `InvoiceNo`, which is not the header to use in code for this workbook.

### 2.6 Polars minimum — accepted provisionally

**What changed:** `polars>=1.24` is declared in `pyproject.toml` and `requirements-dev.txt`; CI is configured for 1.24.0 and latest.

**Why:** the supplied profiling notes report compatibility problems with Polars 1.0. Compatibility is not considered proven until both CI matrix entries pass.

### 2.7 Dataset download script — accepted

**What changed:** a manifest-driven downloader uses official UCI archive URLs, extracts only manifest-listed members, verifies size/SHA-256 before writing, and avoids overwriting existing files unless `--force` is explicit.

**Why:** raw datasets should be reproducibly retrievable without committing large binaries to Git. Checksum verification guards against incomplete downloads or source/archive changes.

### 2.8 Licenses — accepted

**What changed:** project code uses MIT; UCI datasets retain their separate CC BY 4.0 licensing and attribution. `DATA_LICENSES.md` documents the distinction.

**Why:** the repository code license must not be presented as replacing third-party data terms or attribution.

### 2.9 HTML escaping — accepted

**What changed:** HTML output escapes dynamic values; JSON/profile values remain unchanged.

**Why:** source strings are untrusted data, not markup. Escaping prevents a value such as a script tag from being executed by a browser.

## 3. Integration edits made in this package

| Location | Change | Rationale |
|---|---|---|
| `aditya_deliverables/src/` → `src/polars_profiler/` | Moved the starter files into one package | Avoid two competing package roots and make PR targets unambiguous |
| `aditya_deliverables/tests/` → `tests/profiling/` | Moved profiling test placeholders | Keep tests in one tree while preserving Aditya ownership |
| `loader.py` | Added `file_format` and clarified sheet behavior; kept `NotImplementedError` | Align interface without pretending the engine is implemented |
| `benchmark.py` | Added `file_format`; kept `NotImplementedError` | Allow extensionless Adult benchmarking after implementation |
| `statistics_profiler.py` | Documented added fields and denominator semantics | Keep implementation and tests aligned |
| `PROFILING_ENGINE_NOTES.md` | Reconciled accepted decisions and corrected links | Remove contradictions between notes and shared contract |
| `sample_profile_output.json` | Renamed envelope keys to `source`, `schema`, `statistics`, `types` | Match the documented combined output envelope |
| `requirements-dev.txt` | Raised Polars floor to 1.24 | Match the agreed support floor |
| `RAW_DATA_MANIFEST.csv` | Added dataset key, official archive URL, source page, archive member | Make downloads reproducible and verifiable |
| `scripts/download_datasets.py` | Added safe checksum-verified archive extraction | Restore exact files without blind overwrite |
| Quality modules/spec | Added Adult marker, Invoice header, and source-preservation handling | Address the specific dataset issues identified in review |
| `reporting/report.py` | Added HTML escaping and raw-directory write guard | Prevent unsafe rendering and accidental source overwrite |

## 4. What is not claimed as complete

- Aditya's actual profiling implementations are pending; the profiling source files remain explicit skeletons.
- Aditya's profiling tests remain placeholders until completed with his implementation PR.
- No benchmark measurements have been generated.
- The downloader has not been run against UCI from this environment. The supplied files were verified against the original manifest before packaging changes.
- Runtime pytest tests were not executable in this build environment because Polars is not installed. Local/CI test results must be recorded after dependency installation.

## 5. Review checklist for Aditya's PR

- Signatures match `docs/IMPLEMENTATION_CONTRACT.md`.
- Multi-sheet Excel selection fails clearly when ambiguous.
- Extensionless Adult files work with `file_format="csv"`; the test control line is skipped only through explicit reader options.
- The all-null final Adult row is preserved where produced by the agreed reader behavior.
- `Invoice` remains string, including `C...` identifiers.
- Statistics fields and percentage denominators match the definitions above.
- `json.dumps(..., allow_nan=False)` succeeds.
- Tests cover eager/lazy, empty/all-null, malformed, and source-specific cases.
- No raw data files were modified.
- Benchmark claims include actual environment and measurements.
