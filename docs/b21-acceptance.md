# b21 — HA acceptance checklist

Candidate: 2026.12.0b21. Build on tested dev; promote only to beta after
green CI. Beta workflow independently verifies and creates the HACS prerelease.
Main and Championship activation are separate decisions.

## Before upgrade

- [ ] Create a restorable HA backup including `/config/market_insights/`
  and integration configuration/storage. Do not copy a live SQLite database
  while it is being written; use a consistent backup.
- [ ] Record existing core/watchlist instrument counts, latest collection,
  Championship readiness/run ID, receipt mode and latest committed cutoff.
  Preserve credentials privately.
- [ ] Upgrade via HACS prerelease, restart Home Assistant fully, hard-refresh
  the browser (Ctrl+F5) and confirm card footer **2026.12.0b21**. No reset,
  data purge, database migration or official activation is required.
- [ ] Existing price sensors, live polling and technical analysis remain
  available; no duplicate collection or unexpected requests.

## Local history and currency

- [ ] BTC/SEK: 24H, 7D, 30D, 1Y; local history source marked SQLite when
  sufficient. Actual time bounds and counts shown; 30D/1Y uses occupied UTC
  hourly buckets, not OHLC. If data are sparse no fabricated lines appear.
- [ ] BTC/USD: observe the new separate cache after at least two valid paired
  polls; earlier USD history is not reconstructed. Recorder fallback is
  expected initially. Verify no primary quote/receipt reset.
- [ ] AAPL/AVGO (if configured): verify USD sampled history, SEK with enabled
  USD/SEK FX, causal match counts, no misleading SEK points before the
  historical FX match. With unsupported/missing FX, labelled Recorder or
  native USD fallback is expected.
- [ ] Hybrid equity in USD, index (points), enabled international equity
  (native currency): try 30D/1Y. With a matching compatible Easy Stock cache,
  completed exchange dates use daily source. A missing/ambiguous cache should
  produce labelled sampled/Recorder fallback rather than a provider request.
- [ ] Switch Calendar/Trading time and hover real points/gaps on weekday,
  overnight and weekend transitions. Reference trading-time compression is
  only presentation, the gap hover shows elapsed time and no fabricated price.
  Test a narrow/mobile view and a wide desktop view. Check selected currency
  and timeframe stay correct when switching quickly.

## Watchlist and market cards

- [ ] Stocks / Aktier is immediately visible. Search e.g. AVGO or Broadcom
  (if permitted and not already saved); use explicit search only. Verify
  Twelve Data count includes FX and core stocks. Do not deliberately exceed
  provider budget or remove existing watches for testing.
- [ ] Add one desired watch if capacity permits. Check POST confirmation,
  correct instrument type, saved list, duplicate prevention, visibility
  preference, persistence after HA reload/restart and existing history.
  Remove only a watch actually intended for removal.
- [ ] Check Crypto/Stocks/Indices/Commodities tabs, Auto/Manual/All, pins,
  selected detail, responsive single/multiple instrument groups, ticker,
  trend color/previous-close reference, and no clipped prices or controls.
- [ ] Check group counts vs individual OPEN/CLOSED/PRE/POST/outside/unknown
  statuses. Stale source evidence is unknown, not a confirmed current closure.
  No new pre-market feed or authoritative calendar is included.

## Read-only endpoint checks

Use a local HA token, never paste it into chat. The script prints only
response status and limited provenance/count metadata, not request headers.
No additional market-provider calls are triggered by these cache endpoints.

```bash
HA_URL="http://homeassistant.local:8123"
read -rsp "Home Assistant-token: " TOKEN
echo
export HA_URL TOKEN
python3 - <<'PY'
import os, json, urllib.parse, urllib.request, urllib.error

base = os.environ["HA_URL"].rstrip("/") + "/api/market_insights/"
headers = {"Authorization": "Bearer " + os.environ["TOKEN"]}
queries = [
    ("local_history", "crypto:bitcoin", "SEK", 168),
    ("local_history", "crypto:bitcoin", "USD", 24),
    ("local_history", "equity:XNAS:AAPL", "SEK", 168),
    ("daily_chart", "equity:XNAS:AAPL", "USD", 720),
    ("daily_chart", "index:^OMX", "pts", 720),
]
keys = ("storage", "source", "currency", "resolution", "sample_count",
        "point_count", "first_observed_at", "last_observed_at",
        "start_date", "end_date_exclusive", "coverage", "conversion")

for endpoint, instrument, currency, hours in queries:
    query = urllib.parse.urlencode(dict(instrument_id=instrument,
                                      currency=currency, hours=hours))
    print("\n", endpoint, instrument, currency, hours)
    request = urllib.request.Request(base + endpoint + "?" + query,
                                     headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
            print(response.status, json.dumps({k:data[k] for k in keys if k in data},
                                              indent=2, ensure_ascii=False))
    except urllib.error.HTTPError as error:
        print("HTTP", error.code)
PY
unset TOKEN HA_URL
```

A 400 is expected for a disabled/unsupported listing; 503 indicates the
local storage/cache/integration is unavailable. Neither implies a synthetic
history or an external history request. Zero/one points can legitimately
occur while the separate USD cache starts filling.

## Championship and promotion gates

- [ ] Compare readiness, committed cutoff, quote count and receipt journal
  progression after restart/catch-up; old committed period evidence is
  unchanged. Official enabled remains false.
- [ ] Check System collection timing, logs, Pi CPU/RAM and data directory
  size. Separate USD chart cache grows from actual paired observations.
  No extra history-provider calls or primary ledger changes are expected.
- [ ] Standalone dev CI, beta verify/publish and exact tag/commit verified.
- [ ] Real HA runtime, provider availability and desktop/mobile visuals
  verified. If a defect exists, fix on dev and publish a new beta version;
  never overwrite b21. Main and official activation require separate approval.
