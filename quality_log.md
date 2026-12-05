# Data quality log

- File: `data/bank-full.csv` (17 source columns, semicolon delimiter).
- SHA-256: `d1513ec63b385506f7cfce9f2c5caa9fe99e7ba4e8c3fa264b3aaf0f849ed32d`.
- Unit: one campaign record. Data-row number counts from 1 after the header.
- Row flow: **45,211 input → 0 excluded → 45,211 eligible**.
- Outcome rule failures: **0**. Contact-count rule failures: **0**. Both: **0**.
- Exclusion reasons can overlap. The row-level ledger is `data/excluded_rows.csv`.
- Exact repeats across the 17 raw fields after the first occurrence: **0**. Exclusions for repeated values: **0**.

## Unknown category audit

| Source → analysis | Literal unknown in input | Literal unknown among eligible | Blank/unmapped among eligible | Final unknown |
|---|---:|---:|---:|---:|
| `contact` → `contact_type` | 13,020 | 13,020 | 0 | 13,020 |
| `month` → `last_contact_month` | 0 | 0 | 0 | 0 |
| `poutcome` → `prior_outcome` | 36,959 | 36,959 | 0 | 36,959 |

Literal unknowns in out-of-scope raw fields with any occurrence: `job` 288, `education` 1,857.

## Prior contact and retrospective fields

- Never previously contacted (`pdays = -1`): **36,954**.
- Previously contacted (`pdays >= 0`): **8,257**.
- Unknown prior-contact status after validation: **0**.
- Previously contacted with an unknown prior outcome: **5**.
- Missing or invalid last-contact duration among eligible rows: **0**.
- Zero-second last contacts among eligible rows: **3**. Retained for retrospective review.

Unknown labels stay in the eligible denominators. Negative or missing auxiliary fields other than the documented `pdays = -1` sentinel are treated as unknown or blank, depending on the field.

## Reconciliation

Python, SQLite and the SQL export for the Power BI model agree on **45,211 eligible records**, **5,289 subscriptions** and **124,956 recorded contact attempts**.
The SQLite lookup assigns exactly one band per eligible row. All **42** observed three-way segment totals, ratios and **14** qualifying ranks agree across Python and SQL.
