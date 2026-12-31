# Data Interpretation Rules — Read Before Writing Checks

These notes prevent legitimate source conventions from being reported as automatic failures.

## Online Retail II

- The supplied workbook's actual invoice header is `Invoice` (not `InvoiceNo`). UCI's descriptive variable documentation uses `InvoiceNo`; code operating on this workbook must use the literal header `Invoice`.
- Keep `Invoice` as a string. Identifiers beginning with `C` indicate cancellations and must not be converted to null through integer inference.
- Negative `Quantity` values can represent returns/cancellations. Flag them only with an explicitly configured review rule, not a universal `quantity > 0` assertion.
- `Price` is a unit price in sterling. Zero or negative values may warrant review, but the profiler must not decide validity without a configured rule.
- Missing values are present. Report their counts; whether they fail depends on the configured policy and column.
- Keep the two workbook sheets distinct in source metadata; do not silently merge or rename them during loading.

## Bank Marketing

- The source CSV delimiter is `;`, not `,`.
- The supplied UCI version is documented as having no missing values. Literal `unknown` appears in some fields and must not automatically be converted to null.
- `pdays = -1` is a sentinel meaning the client was not previously contacted; do not report it as an invalid negative number by default.
- `duration` is measured in seconds. `y` is the target label (`yes`/`no`), not a numeric measure.
- Repeated contacts can be legitimate. Do not infer duplicates from campaign fields without an agreed key definition.

## Adult

- The files contain historical data derived from the 1994 US Census.
- `adult.data` has no header row; `adult.test` has a leading control line and a target-label convention that includes a trailing period.
- The source's unknown/missing marker is `?`; in supplied raw rows it is commonly preceded by a space (for example, `" ?"`). For checks, configure token `?` and compare after temporary whitespace trimming. Never rewrite the original value.
- `adult.data` and `adult.test` have no `.csv` extension; use `file_format="csv"` explicitly.
- Preserve the trailing all-null row when it is produced by the agreed Polars reader behavior.
- `fnlwgt` is a census final-weight field; do not interpret it as an ordinary transaction count.
- Do not use this dataset to make contemporary social, demographic, or income claims. It is included solely as a technical profiling/validation test source.

## General rules

- Keep raw data immutable. Parsing/normalization must be explicit, reproducible, and non-destructive.
- Distinguish `null`, empty string, whitespace-only string, configured tokens such as `?`, and literal values such as `unknown`.
- Distinguish exact duplicate rows from duplicate values in a single column.
- A statistical outlier is not automatically an invalid record.
- Business rules must name their columns, conditions, severity, and rationale; do not invent universal thresholds.
