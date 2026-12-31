# Collaboration and Git Workflow

## Repository

- Repository: `cigdemsehitoglu/polars-data-quality-profiler`
- Visibility: Public
- Default package: `src/polars_profiler/`
- Aditya's GitHub handle: `DeathSurfing` (invite with Write access after repository creation)

## Suggested sequence

1. Project owner creates the repository, pushes the prepared baseline, and invites Aditya.
2. Aditya implements profiling modules and tests under `src/polars_profiler/io/`, `src/polars_profiler/profiling/`, and `tests/profiling/`.
3. Çiğdem maintains quality checks, reporting, dataset tooling, and project-level tests.
4. Each contributor opens focused pull requests with tests and a clear explanation.
5. Both review the shared contract, run the full suite, and integrate the layers.
6. Add an end-to-end example and actual benchmark results before the first release.

## Pull-request expectations

- Keep each PR focused on one logical change.
- Include tests for changed behavior.
- Explain compatibility or API changes and update the implementation contract if needed.
- Do not include raw-data edits unless explicitly reviewed.
- Cite UCI sources in public documentation.
- Use genuine co-authorship only when both contributors actually made the corresponding contribution and agree to be credited. Do not add a co-author trailer merely to obtain a GitHub badge.

## Review checklist

- Does the change preserve raw input values?
- Are CSV delimiter/header/sheet assumptions explicit?
- Are null markers and sentinel values interpreted according to project docs?
- Are return values JSON-safe and documented?
- Are errors clear rather than silently swallowed?
- Are minimum-version and latest-version tests passing?
- Are benchmark numbers measured and reproducible?
