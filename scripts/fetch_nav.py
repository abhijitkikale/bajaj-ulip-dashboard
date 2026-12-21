"""
Bajaj ULIP NAV + PPFC NAV fetcher.

Reads data/nav_history.json and data/ppfc_history.json, finds the last date
in each, fetches everything after that from the public APIs, and appends.

Bajaj API (discovered via Chrome DevTools, no auth):
  POST https://online.bajajlife.com/OnlineCustomerPortal/ws/Prelogin/azbj_nav_fund_dtls
  Body: {"p_fund_name": "...", "p_from_date": "dd/MM/yyyy", "p_to_date": "dd/MM/yyyy"}

PPFC API:
  GET https://api.mfapi.in/mf/122639   (Direct)
  GET https://api.mfapi.in/mf/122640   (Regular)
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
NAV_FILE = DATA / "nav_history.json"
PPFC_FILE = DATA / "ppfc_history.json"

BAJAJ_URL = "https://online.bajajlife.com/OnlineCustomerPortal/ws/Prelogin/azbj_nav_fund_dtls"
PPFC_DIRECT = "https://api.mfapi.in/mf/122639"
PPFC_REGULAR = "https://api.mfapi.in/mf/122640"

HEADERS = {
    "Accept": "*/*",
    "Content-Type": "application/json",
    "Origin": "https://www.bajajlifeinsurance.com",
    "Referer": "https://www.bajajlifeinsurance.com/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
}

# 24 funds in dashboard column order.
# api_name is what the Bajaj endpoint expects; display_name is for the dashboard.
FUNDS: list[dict] = [
    {"api_name": "Equity Growth Fund - 2",            "display_name": "Equity Growth Fund II"},
    {"api_name": "Pure Stock Fund",                   "display_name": "Pure Stock Fund"},
    {"api_name": "Pure Stock Fund II",                "display_name": "Pure Stock Fund II"},
    {"api_name": "Flexi Cap Fund",                    "display_name": "Flexi Cap Fund"},
    {"api_name": "Blue Chip Equity Fund",             "display_name": "Bluechip Equity Fund"},
    {"api_name": "Focused 25 Fund",                   "display_name": "Focused 25 Fund"},
    {"api_name": "Sustainable Equity Fund",           "display_name": "Sustainable Equity Fund"},
    {"api_name": "India Consumption Fund",            "display_name": "India Consumption Fund"},
    {"api_name": "Accelerator Mid Cap Fund - 2",      "display_name": "Accelerator Mid-Cap Fund II"},
    {"api_name": "Midcap Index Fund",                 "display_name": "Midcap Index Fund"},
    {"api_name": "Small Cap Fund",                    "display_name": "Small Cap Fund"},
    {"api_name": "SmallCap Quality Index Fund",       "display_name": "SmallCap Quality Index Fund"},
    {"api_name": "Nifty Alpha 50 Index Fund",         "display_name": "Nifty Alpha 50 Index Fund"},
    {"api_name": "Nifty 200 Alpha 30 Index Fund",     "display_name": "Nifty 200 Alpha 30 Index Fund"},
    {"api_name": "Nifty 200 Momentum 30 Index Fund",  "display_name": "Nifty 200 Momentum 30 Index Fund"},
    {"api_name": "Nifty 500 Multicap Momentum Quality 50 Index Fund", "display_name": "Nifty 500 Multicap Momentum Quality 50 Index Fund"},
    {"api_name": "Nifty 500 Multifactor 50 Index Fund","display_name": "Nifty 500 Multifactor 50 Index Fund"},
    {"api_name": "BSE 500 Enhanced Value 50 Index Fund","display_name": "BSE 500 Enhanced Value 50 Index Fund"},
    {"api_name": "BSE 500 Dividend Leaders 50 Index Fund","display_name": "BSE 500 Dividend Leaders 50 Index Fund"},
    {"api_name": "Asset Allocation Fund II",          "display_name": "Asset Allocation Fund II"},
    {"api_name": "Dynamic Asset Allocation Fund",     "display_name": "Dynamic Asset Allocation Fund"},
    {"api_name": "Bond Fund",                         "display_name": "Bond Fund"},
    {"api_name": "Individual Short Term Debt Fund",   "display_name": "Individual Short Term Debt Fund"},
    {"api_name": "Liquid Fund",                       "display_name": "Liquid Fund"},
]


def load_history(path: Path) -> dict:
    if not path.exists():
        return {"funds": [], "rows": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_history(path: Path, hist: dict) -> None:
    path.write_text(json.dumps(hist, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def last_date(hist: dict) -> date | None:
    if not hist["rows"]:
        return None
    return datetime.strptime(hist["rows"][-1]["date"], "%Y-%m-%d").date()


def fetch_bajaj_fund(api_name: str, from_d: date, to_d: date) -> dict[str, float]:
    """Return {iso_date: nav} for a single fund."""
    body = {
        "p_fund_name": api_name,
        "p_from_date": from_d.strftime("%d/%m/%Y"),
        "p_to_date":   to_d.strftime("%d/%m/%Y"),
    }
    r = requests.post(BAJAJ_URL, json=body, headers=HEADERS, timeout=30)
    r.raise_for_status()
    js = r.json()
    if js.get("p_error_code") != "SUCCESS":
        print(f"  ! API error for {api_name}: {js.get('p_error_code')} - {js.get('p_message')}", file=sys.stderr)
        return {}
    out: dict[str, float] = {}
    for item in js.get("p_nav_list", []) or []:
        try:
            d = datetime.strptime(item["stringval3"], "%d/%m/%Y").date()
            nav = float(item["stringval4"])
            out[d.isoformat()] = nav
        except (KeyError, ValueError):
            continue
    return out


def fetch_bajaj_all(from_d: date, to_d: date) -> dict:
    """Fetch all 24 funds and merge into a history dict shape."""
    display_names = [f["display_name"] for f in FUNDS]
    # Per-date NAV vector
    date_map: dict[str, list[float | None]] = {}
    for i, f in enumerate(FUNDS):
        print(f"[{i+1:2d}/{len(FUNDS)}] {f['api_name']}", flush=True)
        navs = fetch_bajaj_fund(f["api_name"], from_d, to_d)
        for iso, nav in navs.items():
            vec = date_map.setdefault(iso, [None] * len(FUNDS))
            vec[i] = nav
        time.sleep(0.3)  # be nice to Bajaj
    rows = [{"date": d, "nav": date_map[d]} for d in sorted(date_map)]
    return {"funds": display_names, "rows": rows}


def fetch_ppfc_series(url: str) -> dict[str, float]:
    """Return {iso_date: nav} from mfapi.in."""
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    js = r.json()
    out: dict[str, float] = {}
    for item in js.get("data", []) or []:
        try:
            d = datetime.strptime(item["date"], "%d-%m-%Y").date()
            out[d.isoformat()] = float(item["nav"])
        except (KeyError, ValueError):
            continue
    return out


def merge_rows(existing: list[dict], new_rows: list[dict]) -> list[dict]:
    """Append only strictly newer dates. new_rows must be sorted."""
    last = existing[-1]["date"] if existing else ""
    appended = [r for r in new_rows if r["date"] > last]
    return existing + appended


def update_bajaj() -> int:
    hist = load_history(NAV_FILE)
    if not hist.get("funds"):
        hist["funds"] = [f["display_name"] for f in FUNDS]
    last = last_date(hist)
    today = date.today()
    from_d = (last + timedelta(days=1)) if last else date(2021, 1, 1)
    if from_d > today:
        print(f"Bajaj: already up to date (last = {last})")
        return 0
    print(f"Bajaj: fetching {from_d} to {today}")
    fresh = fetch_bajaj_all(from_d, today)
    before = len(hist["rows"])
    hist["rows"] = merge_rows(hist["rows"], fresh["rows"])
    added = len(hist["rows"]) - before
    save_history(NAV_FILE, hist)
    print(f"Bajaj: +{added} new date rows, total {len(hist['rows'])}")
    return added


def update_ppfc() -> int:
    hist = load_history(PPFC_FILE)
    if not hist.get("funds"):
        hist["funds"] = ["PPFC Direct", "PPFC Regular"]
    last = last_date(hist)
    print(f"PPFC: last = {last}, fetching full series (mfapi doesn't support date range)")
    direct = fetch_ppfc_series(PPFC_DIRECT)
    regular = fetch_ppfc_series(PPFC_REGULAR)
    all_dates = sorted(set(direct) | set(regular))
    new_rows = []
    for iso in all_dates:
        if last and datetime.strptime(iso, "%Y-%m-%d").date() <= last:
            continue
        new_rows.append({"date": iso, "nav": [direct.get(iso), regular.get(iso)]})
    before = len(hist["rows"])
    hist["rows"] = hist["rows"] + new_rows
    added = len(hist["rows"]) - before
    save_history(PPFC_FILE, hist)
    print(f"PPFC: +{added} new date rows, total {len(hist['rows'])}")
    return added


def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    added_b = update_bajaj()
    added_p = update_ppfc()
    print(f"\nDone. Added {added_b} Bajaj rows, {added_p} PPFC rows.")
    return 0 if (added_b + added_p) >= 0 else 1


if __name__ == "__main__":
    sys.exit(main())
