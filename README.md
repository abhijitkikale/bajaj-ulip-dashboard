# Bajaj ULIP · Momentum Dashboard

Public, auto-updating dashboard for a 24-fund Bajaj Allianz ULIP momentum-rotation strategy.

## What it does

- **Strategy**: Weighted lookback-return momentum (15d / 2m by default, configurable) picks the top fund monthly.
- **Defense**: Liquid Fund held when top equity's 2-month return is below the Liquid Fund's. +0.88pp avg CAGR vs no defense across 6 backtest windows.
- **T+1 lag**: Switches modeled with next-trading-day execution, matching the real ULIP constraint.
- **Benchmark**: Parag Parikh Flexi Cap Fund (Regular plan).

## Architecture

```
bajaj-ulip-dashboard/
├── index.html               ← dashboard; opens in any browser
├── data/
│   ├── nav_history.json     ← 24-fund NAV history (public market data)
│   ├── ppfc_history.json    ← PPFC Direct + Regular NAV history
│   └── fund_meta.json       ← fund list, categories, API mapping
├── scripts/
│   ├── fetch_nav.py         ← daily append from Bajaj + mfapi.in
│   └── seed_from_excel.py   ← one-time seed from the Excel source
└── .github/workflows/
    └── nav_update.yml       ← cron 20:00 IST Mon–Fri
```

## Data flow

1. **Daily (automatic)**: GitHub Action runs at 20:00 IST on weekdays → reads last date from `data/nav_history.json` → fetches new days from Bajaj's public `azbj_nav_fund_dtls` endpoint → appends → commits → GitHub Pages redeploys.
2. **Dashboard**: `fetch('data/nav_history.json')` on load; no server required.
3. **Portfolio value** (optional): stored in `localStorage` on your device only, never committed.

## Data sources

- **Bajaj NAV**: `https://online.bajajlife.com/OnlineCustomerPortal/ws/Prelogin/azbj_nav_fund_dtls` (public, no auth; discovered via browser DevTools).
- **PPFC NAV**: `https://api.mfapi.in/mf/122639` (Direct), `122640` (Regular).

All NAVs are public market data.

## Manual run

```bash
# One-time seed from the Excel export (first time only)
python scripts/seed_from_excel.py path/to/Bajaj_NAV_YYYY-MM-DD.xlsx

# Append latest (runs daily via Action, but can be run locally too)
python scripts/fetch_nav.py
```

## Disclaimer

Educational/research only. Not investment advice. NAVs republished from Bajaj Allianz Life Insurance's public pages; this project is not affiliated with Bajaj Allianz.
