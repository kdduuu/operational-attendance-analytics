# Operational Attendance Analytics

An end-to-end Python and Power BI project for operational attendance analysis, using an entirely synthetic source. The original extraction, validation, transformation, analytical model and automated processing architecture are preserved. This demonstration does not contain company records.

## Overview

The pipeline reads a ZIP of spreadsheets with two fortnightly sections per worksheet, preserves source-cell provenance, handles inconsistent dates and descriptions, expands periods into candidate daily records, flags duplicates, applies a reference schedule, separates special events, estimates explicitly recorded time, standardizes entities and exports a dimensional model for Power BI.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
# Generate only if dados/brutos/2026.zip does not exist:
.\.venv\Scripts\python.exe -m src.gerar_base_ficticia
.\.venv\Scripts\python.exe -m src.processar_base
```

The generator refuses to overwrite an existing ZIP. All generated records are fictional and reproducible. The original 153 tests are preserved, with fictional identifiers replacing company labels. The pipeline executes 11 stages and stops if any fails.

## Analytical model

`dados/processados/modelo_bi/` contains `fato_ausencias`, `fato_eventos`, `dim_calendario`, `dim_condutor`, `dim_empresa_vinculo`, `dim_operacao` and `auditoria_apuracao` as UTF-8 semicolon-delimited CSV files. The daily fact uses provisional nominal identity and date as its grain. Special events are not additive to daily absences.

## Demonstration results

| Metric | Synthetic dataset |
|---|---:|
| Workbooks | 96 |
| Worksheets | 984 |
| Source absence entries | 1,480 |
| Duplicate candidate rows excluded | 55 |
| Eligible daily occurrences | 1,383 |
| Full-day absences | 967 |
| Partial-day absences | 345 |
| Unspecified duration | 71 |
| Drivers with eligible absences | 77 |

The figures are counts, not absenteeism rates. Missing justification is not proof of an unjustified absence. Declared minutes and elapsed intervals are distinct and do not establish net working time lost. A Monday–Saturday reference schedule is provisional; individual schedules are not inferred.

## Power BI

The demonstration report preserves the original four-page design, model and DAX: executive overview, company/operation/justification, drivers and duration, methodology and validation. Its seven data sources were switched to the synthetic CSVs and the visible figures were checked against the pipeline. See [report methodology and results](docs/POWER_BI_DEMO.md). The local PBIX is excluded from version control because its imported model has not been independently audited for retained confidential metadata. [View the four-page Power BI demonstration report (PDF)](relatorios/Gest%C3%A3o%20de%20Frequ%C3%AAncia%20Operacional%20-%20Demo.pdf).

## Publication

Generated data are ignored by Git and reproducible through the generator. Do not add the original PBIX, original spreadsheets, internal documentation, or corporate exports. Publish only after confirming authorization for the reused code and reviewing the demonstration report for confidential metadata and retained records.
