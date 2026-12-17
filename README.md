# Operational Attendance Analytics

A compact, independent demonstration of an attendance data pipeline: Excel ingestion, data quality checks, daily occurrence modeling and Power BI-ready exports.

**All demo records are synthetic.** This repository contains no employer datasets, names, internal documents, or corporate code. Its rules and schema are illustrative, not an official attendance policy.

## What it demonstrates

- Excel ingestion with Python and `openpyxl`.
- Explicit and incomplete dates, interval expansion and a configurable-by-code reference schedule (Monday–Saturday in this example).
- Duplicate detection at driver/date level; conflicting classifications are retained for review instead of arbitrarily choosing one.
- Full-day, partial-day and unknown-duration occurrences; missing reasons remain unknown.
- Source-level traceability (workbook, worksheet and row).
- Automated validation and reproducible CSV exports for BI.

## Quick start

Requires Python 3.10+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python -m src.pipeline --demo
```

The demo generates its own workbook. There is no need to download real data. Run `--demo` again to regenerate the same synthetic example. The generated files are ignored by Git.

## Pipeline

```mermaid
flowchart LR
    A[Synthetic Excel workbook] --> B[Date and schema validation]
    B --> C[Expand intervals]
    C --> D[Schedule and duplicate checks]
    D --> E[Daily attendance fact]
    D --> F[Audit records]
    E --> G[Summary metrics]
    E --> H[Power BI]
    G --> H
```

## Verified demo results

| Metric | Value |
|---|---:|
| Worksheets | 6 |
| Source records | 66 |
| Daily candidates before exclusions | 100 |
| Duplicate candidates excluded | 5 |
| Sunday candidates retained for review | 8 |
| Conflicting candidates retained for review | 2 |
| Daily occurrences | 85 |
| Full-day occurrences | 72 |
| Partial-day occurrences | 12 |
| Unknown duration | 1 |
| Distinct drivers with occurrences | 10 |
| Full-day source records represented | 42 |

Two invalid source records are also retained for review before daily expansion. Six automated tests cover date parsing, reconciliation, uniqueness, traceability, schema validation and CSV exports.

**Interpretation:** 72 full-day occurrences correspond to 42 distinct source records. A multi-day record can represent several dates, and several drivers can be absent on the same calendar day. Missing justification is not evidence of an unjustified absence.

## Output files

Generated in `data/output/`:

| File | Purpose |
|---|---|
| `attendance.csv` | Daily fact, one row per driver/date |
| `audit.csv` | Review cases, duplicates, Sunday candidates and date inferences |
| `summary.csv` | Reproducible aggregate counts |

An alternative workbook can be processed with `python -m src.pipeline --source path/to/workbook.xlsx --output data/output`. Each worksheet must use the title `YYYY-MM` for incomplete-date inference and the exact headers `Driver`, `Operation`, `Start`, `End`, `Duration`, `Reason`. The demo is not a universal Excel parser.

## Power BI integration

Import `attendance.csv` and `summary.csv` as separate tables. Set `attendance[date]` to Date and `summary[value]` to Whole number. Keep the audit table separate from occurrence totals.

Example DAX measures (name the first table `attendance`):

```dax
Occurrences = COUNTROWS(attendance)
Full Days = CALCULATE([Occurrences], attendance[duration] = "FULL")
Partial Days = CALCULATE([Occurrences], attendance[duration] = "PARTIAL")
Drivers = DISTINCTCOUNT(attendance[driver])
```

Suggested report pages: executive overview, operational breakdown, individual and period analysis, and methodology. Use a calendar dimension when building date filters. This repository provides the data pipeline and BI-ready exports; an authored PBIX or dashboard screenshot is not included in this initial version.

## Limitations

The reference schedule does not establish actual scheduled shifts or holidays. No total working-hours loss or absenteeism rate can be derived without real schedules and denominators. Date inferences and review cases are explicitly recorded; audit rows and daily facts are different units and should not be added indiscriminately.

## Stack

Python · openpyxl · pytest · CSV · Power BI (integration target)
