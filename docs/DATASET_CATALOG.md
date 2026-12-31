# Dataset Catalog

All three real datasets were sourced from their official UCI Machine Learning Repository pages and are restored to `data/raw/` as described in [`data/README.md`](../data/README.md); they are not part of the repository. Five intentionally imperfect synthetic CSVs are included under `data/synthetic/`.

## Real datasets

### 1. UCI Online Retail II — dataset ID 502

- **File:** `data/raw/uci_online_retail_ii/online_retail_II.xlsx`
- **Workbook sheets:** `Year 2009-2010` (525,461 data rows) and `Year 2010-2011` (541,910 data rows).
- **Total:** 1,067,371 data rows across two sheets; 8 columns per sheet.
- **Actual workbook headers:** `Invoice`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `Price`, `Customer ID`, `Country`.
- **UCI variable-label difference:** UCI's descriptive documentation calls the invoice variable `InvoiceNo`; the supplied workbook's literal header is `Invoice`.
- **Important loader rule:** set `Invoice` to string so `C...` cancellation identifiers remain intact. Keep workbook sheets distinct.
- **Source page:** https://archive.ics.uci.edu/dataset/502/online%2Bretail%2Bii
- **Official archive:** https://archive.ics.uci.edu/static/public/502/online%2Bretail%2Bii.zip
- **Citation:** Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D.
- **License:** CC BY 4.0; retain attribution.

### 2. UCI Bank Marketing — dataset ID 222, selected `bank.zip` version

- **Files:** `data/raw/uci_bank_marketing/bank-full.csv`, `bank.csv`, and `bank-names.txt`.
- **Main file:** `bank-full.csv` — 45,211 data rows, 17 columns including target `y`.
- **Sample file:** `bank.csv` — 4,521 data rows, same 17-column version.
- **Delimiter:** semicolon (`;`); fields are quoted in the original files.
- **Version selection:** the outer UCI archive contains bank.zip and bank-additional.zip. The manifest selects the three files from the nested bank.zip archive (bank.zip/bank-full.csv, bank.zip/bank.csv, and bank.zip/bank-names.txt) and excludes the 20-input bank-additional.zip version from v1.
- **Source page:** https://archive.ics.uci.edu/dataset/222/bank%2Bmarketing
- **Official archive:** https://archive.ics.uci.edu/static/public/222/bank%2Bmarketing.zip
- **Citation:** Moro, S., Rita, P., & Cortez, P. (2014). *Bank Marketing* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5K306.
- **License:** CC BY 4.0; retain attribution.

### 3. UCI Adult — dataset ID 2

- **Files:** `data/raw/uci_adult/adult.data`, `adult.test`, `adult.names`, `old.adult.names`, and `Index`.
- **Records:** 32,561 training records in `adult.data` and 16,281 test records in `adult.test` (48,842 total, excluding file-level control/blank lines).
- **Columns:** 14 predictor attributes plus the income target label.
- **Format notes:** `adult.data` has no header row. `adult.test` begins with the non-record line `|1x3 Cross validator`; test-set income labels include a trailing period, for example `<=50K.`. Use `file_format="csv"` and explicit reader settings; keep raw files unchanged.
- **Missing marker:** `?` is used for unknown values in relevant fields and may have leading whitespace in raw rows (for example, `" ?"`). Trim only for comparison.
- **Source page:** https://archive.ics.uci.edu/dataset/2/adult
- **Official archive:** https://archive.ics.uci.edu/static/public/2/adult.zip
- **Citation:** Becker, B. & Kohavi, R. (1996). *Adult* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5XW20.
- **License:** CC BY 4.0; retain attribution.

## Synthetic fixtures

These five small files intentionally contain data-quality edge cases. They are project-created software test fixtures, not real-world observations or representative samples.

| File | Intended coverage |
|---|---|
| `synthetic_missing_values.csv` | Empty customer, product, quantity, and price values |
| `synthetic_duplicate_records.csv` | Repeated full rows and repeated identifiers |
| `synthetic_invalid_dates.csv` | Impossible dates, malformed date strings, and blank dates |
| `synthetic_mixed_types.csv` | Text in numeric-looking fields, blanks, and mixed boolean representations |
| `synthetic_business_rule_violations.csv` | Zero/negative quantities and prices, category casing differences, and currency differences |

## Data inventory summary

| Dataset | Files | Records (as supplied) | Format |
|---|---:|---:|---|
| Online Retail II | 1 workbook | 1,067,371 across two sheets | XLSX |
| Bank Marketing | 3 files | 45,211 main + 4,521 sample | CSV + TXT |
| Adult | 5 files | 32,561 train + 16,281 test | CSV-like text + TXT |
| Synthetic fixtures | 5 CSVs | 5–6 rows per file | CSV |

Exact source-file byte sizes and SHA-256 checksums are recorded in `data/RAW_DATA_MANIFEST.csv`. The downloader extracts only listed archive members and verifies each file before writing.
