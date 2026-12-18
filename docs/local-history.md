# Local chart history (b21-dev1)

MarketInsights already persists primary quotes independently of Home Assistant
Recorder. The authenticated local chart API reads that existing ledger without
creating a database, changing its schema, updating receipts, or contacting a
provider. The read runs in the HA executor.

```text
GET /api/market_insights/local_history?instrument_id=crypto%3Abitcoin&currency=SEK&hours=168
```

Allowed periods: 24, 168, 720 and 8760 hours, relative to the backend UTC clock.
Only currently enabled crypto (CoinGecko SEK) and configured/active Twelve Data
equities (USD) and FX (native quote currency) are accepted. Source is determined
by the backend, not supplied by the caller. Invalid scope returns 400; unavailable
integration/storage returns 503. Empty valid series return 200 with zero points.
No imported or external history is mixed into the response.

The schema-1 response contains instrument, currency, source, requested window,
actual first/last observation, sample count, displayed point count, resolution
and observed/received timestamps for each selected quote. Through seven days
all stored observations in the window are returned. Longer periods select the
last real observation in each occupied UTC hour, keeping its actual timestamp.
No empty hour is fabricated. This is a sampled series, **not** daily closes,
OHLC, verified session coverage or a total-return series. At most 60,000 input
rows are allowed; excess or invalid stored observations fail rather than
silently truncating. Future receipts are excluded.

The detail chart prefers SQLite in supported native currencies when at least
two points are available. Otherwise it explicitly labels the Recorder fallback.
USD crypto and converted SEK equity history still use Recorder. Easy Stock
daily history, index bar/snapshot history, international equities, commodities,
on-demand CoinGecko history and mini-chart loading retain their existing paths.
The chart does not merge backfilled, converted or different-source observations.
Partial history is shown with actual observation bounds; bounds are not proof
of contiguous coverage.

Live polling, provider budgets, signal eligibility, the Championship receipt
stream and its reproducible decision inputs are unchanged. Existing persistent
data is neither migrated nor purged.

## b21 follow-up

- dev2: implemented calendar/reference trading-time detail axes, shaded gap
  markers and matching crosshair/labels; see [session charts](session-charts.md).
  Reference schedules are not verified historical exchange calendars.
- dev3: verified daily-close series for longer periods where available, currency
  provenance and coverage diagnostics. Keep adjusted/unadjusted and sample/close
  semantics explicit.
- Extended hours feasibility: check whether local Easy Stock provides real
  pre-/post-market observations with timestamps and session classification;
  check Twelve Data plan access before any new calls. A session flag alone is
  not a valid quote. Do not inject extended-hours history into strategy evidence.
- dev4: compact market cards, Watchlist search and status consistency.
- Final beta requires version/doc sync, CI and HA runtime verification;
  keep the main branch and Championship 2027 readiness protected.
