# b9 On-demand history
Authenticated HA GET endpoint for enabled crypto instruments. SEK/USD, hourly requests up to 100 days, daily up to 365 days subject to Demo coverage. UI Local/On-demand, date inputs UTC midnight (end boundary), explicit fetch, currency selector. Preset 1Y uses 364 days to avoid moving API cutoff. Bounded memory cache (32 ranges, 24-hour TTL, lazy eviction), exact minute-rounded request keys, serialized misses and two-second cooldown. No persistent imports or automatic deletions. External charts separate from live Recorder trends and championship. No 5Y, equity/FX history or automatic refresh of external charts. HA runtime and real API validation required. Commodities roadmap: precious metals first, provider entitlements TBD; no ETF/funds/bonds scope.

## b21-dev4 — market overview and Watchlist

- Market groups are responsive to the **card** width, not the browser viewport:
  one column below 640px, two at 640px, three at 1050px, four at 1440px.
  Multi-instrument groups span available columns; singleton groups fill their
  grid cells with no separate 250px maximum tile width. Desktop singleton
  cards place the price beside the sparkline. On narrow cards the contents
  stack. Session, price unit, secondary currency, trend basis, signal and
  attention metadata remain available. No history or signal model changes.
- Session status uses a single provider-evidence function in group summaries,
  individual cards and detail diagnostics. Closed, open, pre-market,
  post-market and outside reported bounds are distinct; unavailable and
  stale/unknown are not reported as closed. A stale/unknown tooltip preserves
  the last provider report, when present. Source status and receipt age are
  checked as before (max of 45 min or twice configured interval), and
  Easy Stock requires a fresh source-state timestamp. Crypto is continuous
  trading, not a guarantee of quote freshness. A presentation-only minute
  timer refreshes a changed session state without querying the provider.
  No verified exchange calendar or new extended-hours feed.
- Watchlist exposes separate, prominent Crypto and Stocks/NASDAQ controls,
  remembers the last type in browser storage, and presents search results
  and saved instruments side by side where space permits. Search is explicit
  (button/Enter, 2–100 chars), never automatic. The GET response supplies
  crypto and Twelve Data capacities; the latter includes configured FX and
  baseline equities. Add/remove uses the existing authenticated API. Duplicate,
  core-crypto, full-capacity and non-admin actions are disabled in the UI;
  the server remains authoritative. The confirmed POST response updates the
  list immediately, including capacity delta, and is retained if a subsequent
  refresh fails while HA reloads. Capacity reflects the last successful read
  plus confirmed mutations; refresh for current multi-client state. Search
  responses for obsolete input are discarded. Overview visibility is kept in
  the existing browser-local preference, not the backend watchlist.
- The API, manifest version, strategy and Championship code are unchanged.
  HA/HACS runtime verification is still required before promotion.
