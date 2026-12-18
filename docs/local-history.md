# Local chart history (b21-dev1–dev3)

MarketInsights already persists primary quotes independently of Home Assistant
Recorder. The authenticated local chart API reads that existing ledger without
creating a database, changing its schema, updating receipts, or contacting a
provider. The read runs in the HA executor.

```text
GET /api/market_insights/local_history?instrument_id=crypto%3Abitcoin&currency=SEK&hours=168
```

Allowed periods: 24, 168, 720 and 8760 hours, relative to the backend UTC clock.
Only currently enabled crypto (CoinGecko SEK/USD) and configured/active Twelve Data
equities (USD, or SEK when USD/SEK is enabled) and FX (native quote currency) are accepted. Source is determined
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

The detail chart prefers the validated daily cache for 30D/1Y when eligible,
then SQLite if at least two observations are available, otherwise explicitly
labeled Recorder snapshots. No different-source series are stitched together.
On-demand CoinGecko history and mini-chart loading retain their existing paths.

### Currency provenance (dev3)

- Actual CoinGecko USD observations paired with SEK in the same collected
  receipt are persisted to `chart_currency.sqlite3`, starting when b21 is
  installed. Older USD history is not reconstructed. The separate database
  has no Championship receipt triggers; failures do not block collection.
- USD stocks may be displayed in SEK using the newest stored USD/SEK
  observation at or before each stock observation, known by the stock receipt,
  no older than 60 minutes. Missing matches are omitted. Each projected point
  carries the original USD value, rate, FX observation and receipt timestamps.
  The response reports matched/input counts. This is a conversion of observed
  prices, not an actual SEK trade or daily total-return series.
- For crypto charts, coverage reports occupied/completed UTC-aligned buckets
  of the **current configured** collection cadence, excluding partial boundary
  buckets. Changes of cadence in historical periods are not reconstructed.
  It is not a forecast confidence score.
- Daily USD equity closes are never converted using date-only or present-day FX.

### Daily cache (dev3)

```text
GET /api/market_insights/daily_chart?instrument_id=equity%3AXNAS%3AAAPL&currency=USD&hours=720
```

Allowed periods: 720 and 8760 hours, interpreted as 30 and 365 exchange-local
calendar days. Eligible instruments: active hybrid Twelve Data USD equities,
enabled Easy Stock indices (pts), opted-in international Easy Stock equities
(native currency). No API calls to Yahoo or Twelve Data. A unique enabled Easy
Stock entity and a unique successful local cache must match the configured
provider symbol and reference currency. This depends on the Easy Stock cache
interface; absent/incompatible data fails closed. Current local exchange date,
weekends, conflicting prices and invalid rows are excluded or rejected.
There is no claim of verified exchange/type or known corporate-action adjustment.
The daily chart uses exchange dates, not fabricated closing timestamps, and
displays observed/reference weekdays (not a verified holiday calendar).
The provider may have substantially fewer cached days than the requested range;
the chart does not fetch missing history to fill it.

When daily data is unavailable, the UI labels fallback to sampled history or
Recorder. Recorder fallback shows its own stored observations and is not
equivalent to the causal FX projection. No new provider requests, no changes
to strategy eligibility, Championship decisions, primary quote schema or
receipt journal, and no purge/migration of earlier data.

## b21 follow-up

- dev2: implemented calendar/reference trading-time detail axes, shaded gap
  markers and matching crosshair/labels; see [session charts](session-charts.md).
  Reference schedules are not verified historical exchange calendars.
- dev3: implemented cache-only daily history, separate USD crypto persistence,
  causal historical FX conversion, and bounded coverage diagnostics. Actual
  Easy Stock cache availability must still be verified in Home Assistant.
- Extended hours feasibility: check whether local Easy Stock provides real
  pre-/post-market observations with timestamps and session classification;
  check Twelve Data plan access before any new calls. A session flag alone is
  not a valid quote. Do not inject extended-hours history into strategy evidence.
- dev4: compact market cards, Watchlist search and status consistency.
- b21 beta acceptance: see [HA acceptance checklist](b21-acceptance.md).
  Stable promotion and Championship activation remain separate gates.
