# Aditya — Profiling Engine Handoff Checklist

- [ ] Implement `io/loader.py` according to the agreed public signatures.
- [ ] Implement `describe_source` metadata and Excel sheet discovery.
- [ ] Implement `profile_schema` with stable dtype/category labels.
- [ ] Implement `profile_statistics` with all required keys and exact percentage denominators.
- [ ] Implement `analyze_types` and document full-scan/sample limitations.
- [ ] Implement `benchmark_dataset`, including `file_format`.
- [ ] Complete the profiling tests under `tests/profiling/`.
- [ ] Test Polars 1.24.0 and a current Polars release.
- [ ] Test Bank delimiter and sentinel behavior.
- [ ] Test Adult extensionless CSV handling, control-line setting, missing marker observations, and blank-row preservation.
- [ ] Test Online Retail II `Invoice` string preservation and explicit sheet selection.
- [ ] Confirm every result serializes with `json.dumps(..., allow_nan=False)`.
- [ ] Record actual benchmark environment, commands, units, and measurements.
- [ ] Open a focused PR and include a short handoff note.
- [ ] Confirm no file under `data/raw/` was modified.

The current profiling modules and profiling tests are intentionally placeholders. This checklist does not imply that any item above has already been completed.
