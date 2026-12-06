# b13 Global Market Bar — provider capability gate

Candidate indices: OMXS30, DAX, FTSE 100, S&P 500, Nasdaq 100, Dow Jones, Nikkei 225, Hang Seng, VIX. No assumption of free-plan entitlement or exact provider symbol. Verify exact index identity, exchange, currency, quote timestamp, previous close and market status before enabling. Never substitute ETFs or CFDs silently.

Twelve Data Basic: 800 credits/day, 8/min subject to account limits. Current six symbols at 30 min consume up to 288 credits/day assuming one credit per symbol. Index collection must be separately opt-in, staggered from existing collection, and bounded; nine indices at hourly cadence would add at most 216 one-credit requests/day, but actual endpoint weights and minute quota must be verified. Do not enable unsupported instruments automatically.

UI target: header index chips with index points and previous-session percentage change, separate Indices tab, optional ticker entries. Market status from provider explicitly labelled until exchange calendars including holidays and early closes are verified; unknown is not closed. VIX follows its own session. No effect on Championship or trading universe.

Provider references: https://twelvedata.com/indices ; https://twelvedata.com/pricing ; https://support.twelvedata.com/en/articles/5620513-how-to-find-all-available-symbols-at-twelve-data

Pending: account-level probe, exact symbol and exchange mapping, licensing/plan display rights, implementation and runtime tests.

## b14 UI
Index entities auto-discovered by instrument_id. Global bar and Indices workspace, points only, previous-close trend, provider-labelled session status. Header/ticker toggles per instrument in System, browser-local. Index chart uses actual HA Recorder snapshots marked active by source, not historical Yahoo bars; no extra provider calls. No authoritative calendar yet. Provider diagnostics distinguish HA state update from quote observation.

For Easy Stock 30D and 1Y detail charts, use authenticated `/api/easy_stock/history?symbol=...` (cached daily data). No synthetic time-of-day on daily point tooltips. The 24H/7D charts and minigraphs rely on local snapshots; last-session intraday backfill remains pending.
