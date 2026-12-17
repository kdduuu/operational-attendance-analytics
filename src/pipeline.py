"""Independent attendance analytics demo; all included examples are synthetic."""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook

ROOT = Path(__file__).resolve().parents[1]
HEADERS = ("Driver", "Operation", "Start", "End", "Duration", "Reason")
FACT_FIELDS = ("driver", "operation", "date", "duration", "reason", "source", "sheet", "row")
AUDIT_FIELDS = ("source", "sheet", "row", "date", "status", "detail")


def generate_demo(path: Path) -> None:
    """Build a deterministic workbook without using any real records."""
    path.parent.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    book.remove(book.active)
    for month in range(1, 7):
        sheet = book.create_sheet(f"2026-{month:02d}")
        sheet.append(HEADERS)
        for i in range(1, 9):
            day = 2 + (i * 3 + month) % 20
            start = date(2026, month, day)
            while start.weekday() == 6:
                start += timedelta(days=1)
            sheet.append((f"Driver {i:02d}", f"Route {(i - 1) % 3 + 1}",
                          start.strftime("%d/%m") if i % 3 == 0 else start,
                          None, "PARTIAL" if i % 4 == 0 else "FULL",
                          "Documented" if i % 3 == 0 else None))
        # An interval; the explicit duplicate is retained in the audit, not counted twice.
        sheet.append(("Driver 09", "Route 2", date(2026, month, 10),
                      date(2026, month, 16), "FULL", "Documented"))
        sheet.append(("Driver 09", "Route 2", date(2026, month, 12),
                      None, "FULL", "Documented"))
    jan = book["2026-01"]
    jan.append(("Driver 10", "Route 1", "31/02", None, "FULL", None))
    jan.append(("Driver 10", "Route 1", "23/01", "21/01", "FULL", None))
    jan.append(("Driver 11", "Route 3", "24/01", None, None, None))
    jan.append(("Driver 12", "Route 2", "25/01", None, "FULL", None))  # Sunday
    jan.append(("Driver 13", "Route 2", "27/01", None, "FULL", None))
    jan.append(("Driver 13", "Route 2", "27/01", None, "PARTIAL", None))
    book.save(path)
    book.close()


def parse_date(value, competence: str) -> tuple[date, bool]:
    if isinstance(value, datetime):
        return value.date(), False
    if isinstance(value, date):
        return value, False
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing date")
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date(), False
        except ValueError:
            pass
    try:
        year, month = map(int, competence.split("-"))
        date(year, month, 1)  # validate the sheet competence
        d, m = map(int, value.split("/"))
        return date(year, m, d), True
    except (ValueError, TypeError) as exc:
        raise ValueError("unrecognized or invalid date") from exc


def process(path: Path):
    candidates = defaultdict(list)
    audit = []
    counts = Counter()

    def note(origin, status, detail, day=""):
        audit.append({**origin, "date": str(day), "status": status, "detail": detail})

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet in book.worksheets:
            rows = iter(sheet.values)
            if tuple(next(rows, ())) != HEADERS:
                raise ValueError(f"Unexpected schema in worksheet {sheet.title}")
            counts["worksheets"] += 1
            for number, values in enumerate(rows, 2):
                if not any(v is not None for v in values):
                    continue
                counts["source_records"] += 1
                origin = {"source": path.name, "sheet": sheet.title, "row": number}
                driver, operation, start, end, duration, reason = values
                driver = " ".join(str(driver or "").upper().split())
                operation = " ".join(str(operation or "").upper().split())
                duration = str(duration or "UNKNOWN").strip().upper()
                reason = str(reason or "NOT RECORDED").strip().upper()
                try:
                    if not driver or not operation or duration not in {"FULL", "PARTIAL", "UNKNOWN"}:
                        raise ValueError("missing identity/operation or invalid duration")
                    a, inferred_a = parse_date(start, sheet.title)
                    b, inferred_b = parse_date(end, sheet.title) if end is not None else (a, False)
                    if b < a or (b - a).days > 366:
                        raise ValueError("invalid interval")
                except ValueError as exc:
                    note(origin, "REVIEW", str(exc))
                    continue
                if inferred_a or inferred_b:
                    counts["inferred_date_records"] += 1
                    note(origin, "DATE_INFERRED", "year taken from worksheet competence")
                for offset in range((b - a).days + 1):
                    day = a + timedelta(days=offset)
                    counts["candidate_days"] += 1
                    if day.weekday() == 6:
                        note(origin, "SUNDAY_REVIEW", "outside reference schedule", day)
                        continue
                    item = {**origin, "driver": driver, "operation": operation,
                            "date": day.isoformat(), "duration": duration, "reason": reason}
                    candidates[driver, day].append(item)
    finally:
        book.close()

    fact = []
    for _, group in sorted(candidates.items()):
        signatures = {(r["operation"], r["duration"], r["reason"]) for r in group}
        if len(signatures) > 1:
            for item in group:
                note({k: item[k] for k in ("source", "sheet", "row")},
                     "CONFLICT_REVIEW", "different classifications for the same driver/date", item["date"])
            continue
        fact.append(group[0])
        for item in group[1:]:
            note({k: item[k] for k in ("source", "sheet", "row")},
                 "DUPLICATE", "matching driver/date and classification", item["date"])
    counts["occurrences"] = len(fact)
    counts["full_days"] = sum(r["duration"] == "FULL" for r in fact)
    counts["partial_days"] = sum(r["duration"] == "PARTIAL" for r in fact)
    counts["unknown_duration"] = sum(r["duration"] == "UNKNOWN" for r in fact)
    counts["drivers"] = len({r["driver"] for r in fact})
    counts["full_day_source_records"] = len({(r["source"], r["sheet"], r["row"])
                                              for r in fact if r["duration"] == "FULL"})
    for status in ("REVIEW", "SUNDAY_REVIEW", "CONFLICT_REVIEW", "DUPLICATE"):
        counts[status.lower()] = sum(r["status"] == status for r in audit)
    return fact, audit, counts


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run(source: Path, output: Path):
    fact, audit, counts = process(source)
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "attendance.csv", FACT_FIELDS, fact)
    write_csv(output / "audit.csv", AUDIT_FIELDS, audit)
    write_csv(output / "summary.csv", ("metric", "value"),
              ({"metric": key, "value": value} for key, value in counts.items()))
    print("\nOPERATIONAL ATTENDANCE ANALYTICS\n" + "-" * 48)
    for key, value in counts.items():
        print(f"{key.replace('_', ' ').capitalize():<38}{value:>10,}")
    print("-" * 48 + f"\n[OK] CSV exports: {output}\nProvisional volumes, not absenteeism rates.")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Generate and process synthetic data")
    parser.add_argument("--source", type=Path, help="Workbook using the documented demo schema")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "output")
    args = parser.parse_args()
    if args.demo and args.source:
        parser.error("Choose --demo or --source, not both")
    if args.demo:
        source = ROOT / "data" / "demo" / "synthetic_attendance.xlsx"
        generate_demo(source)
    elif args.source:
        source = args.source
    else:
        parser.error("Specify --demo or --source")
    run(source, args.output)


if __name__ == "__main__":
    main()
