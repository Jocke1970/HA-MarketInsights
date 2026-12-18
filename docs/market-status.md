# b9 market display groundwork
Forex quote parser accepts omitted currency only for exact matching configured FX pairs; explicit conflicting currency rejected. Provider diagnostics expose sanitized error codes, never credentials. Session status uses provider boolean if supplied, otherwise unknown; crypto is 24/7. No exchange calendar or provider delay classification yet. Stock SEK conversion uses USD/SEK observation within 60 minutes of stock observation from same collector result, otherwise unavailable; no synthetic FX rate or historical conversion. Overview grouped by market, actual Recorder first-last observed span displayed; span does not prove continuity. Live validation required. Historical on-demand UI/cache remain pending.

## b18 E — general market registry

Market metadata is separate from instrument identity, provider capabilities and session evidence. Existing IDs (including index:^OMX, equity:XNAS:AAPL and FX pairs) and HA unique IDs are unchanged. Country/market timezone, expected exchange MIC, native/reference currency, reference index and calendar identifier are declared independently. Market timezone is not a provider timestamp or proof of a session. No authoritative holiday/lunch/early-close calendar is installed; all exchange calendars explicitly unverified. Provider-reported OPEN/CLOSED/PRE/POST is normalized only with a successful source; unknown is distinct from closed. Yahoo reported session bounds retain distinct evidence labels. Crypto is continuous by schedule even when quote data are unavailable. FX and futures use UTC as a neutral display zone, not an asserted exchange timezone.

Authenticated GET /api/market_insights/market_registry provides the configured inventory and source capability matrix without querying providers. Existing opt-in settings remain the only enabled collectors. Sweden, Germany and Japan equity listings are disabled candidates, with explicit expected Yahoo symbols, currencies and exchange MICs; their actual source identities are not verified yet. UK/Hong Kong index group metadata is included; no new equity support. No automatic discovery, provider fallback, additional provider credits, exchange-time inference or Championship changes. HA price sensors expose additive market_* metadata and expected_exchange_mic. Market grouping is not a market-wide open/closed inference.


## b21 chart and status projections

The group header, tiles and chart diagnostics share one presentation-level
status evaluation. Receipt age and Easy Stock HA source-update age must be
fresh (max of 45 minutes or twice configured polling interval). Explicit
unknown will not fall back to raw provider flags. A stale report is unknown,
with its last report identified when available; outside reported bounds is
distinct from a provider-reported closed session. These are counts of
displayed instruments, not authoritative exchange state. Crypto's 24/7
schedule does not guarantee quote freshness. Reference regular trading
windows for chart layout are not an exchange-calendar or extended-hours feed.
Historical equity SEK chart projections use only causal FX evidence, as
described in [local history](local-history.md); existing live price logic
is unchanged.
