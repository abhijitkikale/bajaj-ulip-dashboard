"""
One-time seed: read the existing Bajaj NAV Excel + PPFC sheet and emit
data/nav_history.json and data/ppfc_history.json.

Usage:
  python scripts/seed_from_excel.py <path-to-xlsx>

Sheet layout (from the C# tool that writes this file):
  "NAV Database Backup":
    Row 2 header: Col B = "Date", Cols C..Z = 24 fund names
    Row 3+ data:  Col B = date, Cols C..Z = NAVs
  "PPFC NAV":
    Row 1 title row, Row 2 header row
    Row 3+ data, DESCENDING date order: Col A = date, Col C = Direct, Col D = Regular
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, date
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def to_iso(d) -> str | None:
    if isinstance(d, (datetime, date)):
        return d.date().isoformat() if isinstance(d, datetime) else d.isoformat()
    return None


def read_bajaj(xlsx_path: Path) -> dict:
    wb = load_workbook(xlsx_path, data_only=True, read_only=True)
    ws = wb["NAV Database Backup"]

    # Find header row (search rows 1..5 for "Date" in col B)
    header_row = None
    rows = list(ws.iter_rows(min_row=1, max_row=5, values_only=True))
    for idx, row in enumerate(rows, start=1):
        if len(row) >= 2 and str(row[1]).strip() == "Date":
            header_row = idx
            break
    if header_row is None:
        raise SystemExit("Could not find 'Date' header in 'NAV Database Backup' sheet")

    header = rows[header_row - 1]
    # Column indices (0-based): col B is index 1, funds are 2..25 (Cols C..Z)
    fund_names = [str(h).strip() for h in header[2:26] if h]
    if len(fund_names) != 24:
        print(f"WARN: expected 24 fund headers, got {len(fund_names)}", file=sys.stderr)

    rows_out = []
    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        d = to_iso(row[1])
        if not d:
            continue
        navs = []
        for i in range(2, 2 + len(fund_names)):
            v = row[i] if i < len(row) else None
            try:
                navs.append(float(v) if v not in (None, "", " ") else None)
            except (TypeError, ValueError):
                navs.append(None)
        if all(n is None for n in navs):
            continue
        rows_out.append({"date": d, "nav": navs})

    rows_out.sort(key=lambda r: r["date"])
    # De-duplicate by date (keep last)
    seen: dict[str, dict] = {}
    for r in rows_out:
        seen[r["date"]] = r
    rows_out = [seen[d] for d in sorted(seen)]

    return {"funds": fund_names, "rows": rows_out}


def read_ppfc(xlsx_path: Path) -> dict:
    wb = load_workbook(xlsx_path, data_only=True, read_only=True)
    if "PPFC NAV" not in wb.sheetnames:
        print("PPFC NAV sheet not found; emitting empty.", file=sys.stderr)
        return {"funds": ["PPFC Direct", "PPFC Regular"], "rows": []}
    ws = wb["PPFC NAV"]

    rows_out = []
    # Data starts at row 3, Col A = date, Col C = direct, Col D = regular
    for row in ws.iter_rows(min_row=3, values_only=True):
        d = to_iso(row[0]) if row and row[0] else None
        if not d:
            continue
        direct = row[2] if len(row) > 2 else None
        regular = row[3] if len(row) > 3 else None
        try:
            direct_f = float(direct) if direct not in (None, "", " ") else None
        except (TypeError, ValueError):
            direct_f = None
        try:
            regular_f = float(regular) if regular not in (None, "", " ") else None
        except (TypeError, ValueError):
            regular_f = None
        if direct_f is None and regular_f is None:
            continue
        rows_out.append({"date": d, "nav": [direct_f, regular_f]})

    # Excel is descending; we want ascending
    rows_out.sort(key=lambda r: r["date"])
    return {"funds": ["PPFC Direct", "PPFC Regular"], "rows": rows_out}


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/seed_from_excel.py <path-to-xlsx>", file=sys.stderr)
        return 2
    xlsx = Path(sys.argv[1]).resolve()
    if not xlsx.exists():
        print(f"Not found: {xlsx}", file=sys.stderr)
        return 2

    DATA.mkdir(parents=True, exist_ok=True)

    print(f"Reading Bajaj NAV from {xlsx.name} ...")
    bajaj = read_bajaj(xlsx)
    (DATA / "nav_history.json").write_text(
        json.dumps(bajaj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"  wrote data/nav_history.json: {len(bajaj['funds'])} funds, {len(bajaj['rows'])} rows")
    print(f"  range: {bajaj['rows'][0]['date']} -> {bajaj['rows'][-1]['date']}")

    print(f"Reading PPFC NAV from {xlsx.name} ...")
    ppfc = read_ppfc(xlsx)
    (DATA / "ppfc_history.json").write_text(
        json.dumps(ppfc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"  wrote data/ppfc_history.json: {len(ppfc['rows'])} rows")
    if ppfc["rows"]:
        print(f"  range: {ppfc['rows'][0]['date']} -> {ppfc['rows'][-1]['date']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
