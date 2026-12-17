from datetime import date

import pytest
from openpyxl import Workbook

from src.pipeline import HEADERS, generate_demo, parse_date, process, run


def test_incomplete_date():
    assert parse_date("03/02", "2026-02") == (date(2026, 2, 3), True)


def test_explicit_year_preserved():
    assert parse_date("03/02/2025", "2026-02") == (date(2025, 2, 3), False)


def test_invalid_date():
    with pytest.raises(ValueError):
        parse_date("31/02", "2026-02")


def test_demo_reconciles(tmp_path):
    path = tmp_path / "demo.xlsx"
    generate_demo(path)
    fact, audit, counts = process(path)
    assert len({(r["driver"], r["date"]) for r in fact}) == len(fact)
    assert counts["occurrences"] == counts["full_days"] + counts["partial_days"] + counts["unknown_duration"]
    assert counts["candidate_days"] == counts["occurrences"] + counts["duplicate"] + counts["sunday_review"] + counts["conflict_review"]
    assert counts["duplicate"] > 0 and counts["conflict_review"] == 2
    assert counts["review"] == 2 and counts["unknown_duration"] == 1
    assert all(date.fromisoformat(r["date"]).weekday() != 6 for r in fact)
    assert all(r["source"] and r["sheet"] and r["row"] for r in fact)


def test_csv_exports(tmp_path):
    source = tmp_path / "demo.xlsx"
    generate_demo(source)
    run(source, tmp_path / "output")
    assert {p.name for p in (tmp_path / "output").iterdir()} == {"attendance.csv", "audit.csv", "summary.csv"}


def test_schema_mismatch(tmp_path):
    source = tmp_path / "bad.xlsx"
    book = Workbook()
    book.active.append(["wrong column"])
    book.save(source)
    book.close()
    with pytest.raises(ValueError, match="Unexpected schema"):
        process(source)
