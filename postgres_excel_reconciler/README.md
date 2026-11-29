# PostgreSQL ↔ Excel Reconciliation Framework

A configurable Python CLI that fetches records from PostgreSQL, compares them with one Excel worksheet, and writes a formatted `.xlsx` report. It supports composite keys, column mapping, normalization, numeric tolerances, duplicate detection, detailed mismatch values, and configurable SQL parameters.

## Requirements

- Python 3.10 or newer
- PostgreSQL network access and a read-only database account
- An Excel `.xlsx` input file

## Quick start (Windows PowerShell)

```powershell
cd postgres_excel_reconciler
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
Copy-Item .env.example .env
Copy-Item config.example.yaml config.yaml
```

Edit `.env` and set `DATABASE_URL`, for example:

```text
DATABASE_URL=postgresql+psycopg://reconcile_user:your-password@localhost:5432/my_database
```

Put the source workbook at `input/source.xlsx`, then edit `config.yaml`:

1. Set `database.query` to a read-only `SELECT` (or `WITH ... SELECT`) returning the desired fields.
2. Set `excel.file` and `excel.sheet_name`.
3. Set `comparison.key_columns` to the shared unique identifier(s).
4. Optionally set `column_mapping`, `compare_columns`, tolerances, and duplicate columns.
5. Choose the report output path.

Run:

```powershell
reconcile --config config.yaml
# or, without installing the console script:
python -m reconciler.cli --config config.yaml
```

The default report is `reports/reconciliation_report.xlsx`; logs go to `logs/reconciliation.log` and the console.

## Configuration reference

- `database.url_env`: environment variable holding the SQLAlchemy connection URL (default `DATABASE_URL`). You may instead set `database.url` directly, but environment variables are recommended to keep credentials out of configuration files.
- `database.query`: SQL `SELECT`/`WITH` query. Use SQLAlchemy named placeholders such as `:from_date`; values go in `database.parameters`.
- `excel.sheet_name`: worksheet name or zero-based index.
- `excel.column_mapping`: map DB column names to Excel column names, e.g. `{customer_id: Customer ID}`. The DB name is used by key and comparison settings.
- `comparison.key_columns`: required shared key(s); composite keys are supported. Rows with repeated keys are paired in source order and also appear in duplicate tabs.
- `comparison.compare_columns`: selected DB column names; when empty, every common non-key column is compared.
- `comparison.duplicate_columns`: columns whose repeated combinations count as duplicates within each source. Defaults to the key columns.
- `case_sensitive`, `trim_whitespace`, `treat_empty_as_null`: string comparison options. Nulls match nulls.
- `numeric_tolerances`: absolute per-column numeric tolerance, e.g. `{balance: 0.01}`.
- `datetime_precision`: pandas rounding precision such as `seconds`, `milliseconds`, or `minutes`.
- `report.include_source_rows`: controls inclusion of source row numbers in match/mismatch tabs.

## Report tabs

- **Summary**: counts by category.
- **Matching Records**: key and source row for records equal across compared fields.
- **Mismatched Records**: key, database/Excel row numbers, specific mismatch column names, and both values.
- **Unmatched DB / Unmatched Excel**: keys present only in that source, with source row numbers.
- **Duplicates DB / Duplicates Excel**: every row participating in a repeated configured key/value combination.

Excel source row numbers are worksheet row numbers (header is row 1); database row numbers reflect the query result order. Use an `ORDER BY` clause for reproducible ordering.

## Design and security notes

The framework does not modify the database. It rejects SQL that does not begin with `SELECT` or `WITH` and sets the connection transaction read-only. Use a database role with only the necessary `SELECT` privileges. Avoid putting passwords in `config.yaml`; `.env` is ignored by Git. Values are passed as SQL parameters where possible; never interpolate untrusted text into SQL identifiers or query strings.

The tool loads both sources into memory, so very large datasets may need a future streaming or database-side staging strategy. Duplicate keys are paired in original order for field comparisons, with extra occurrences classified as unmatched and all repeated rows separately reported as duplicates. Key columns should identify records uniquely for the cleanest interpretation.

## Troubleshooting

- `Key columns missing`: check spelling and `excel.column_mapping`.
- Connection errors: confirm host/port, credentials, network access, PostgreSQL driver URL (`postgresql+psycopg://`), and database permissions.
- Numeric false mismatches: configure a suitable absolute tolerance.
- Date mismatches: confirm source types/time zones and adjust `datetime_precision`.
- Sheet errors: use the exact worksheet name or a numeric index such as `0`.

