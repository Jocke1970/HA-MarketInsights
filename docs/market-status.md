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

### Swedish local Watchlist (b26 development)

With international equities enabled in the integration options, Watchlist → Sverige / Stockholm searches enabled Easy Stock sensor entities already configured in Home Assistant. Add the desired symbol to Easy Stock first; MarketInsights neither searches the entire Stockholm exchange nor creates new Easy Stock entities. Search requires an unambiguous exact Yahoo-style `.ST` symbol and SEK currency; explicitly incompatible security types are rejected, but missing type metadata is not proof of equity identity. Stockholm MIC is expected, not independently verified.

Up to 20 Swedish listings (including the original five) can be selected. Existing SE/DE/JP selections are preserved; the US Twelve Data credit budget is unchanged. Add/remove persists the selection in the integration options; removal does not delete the underlying Easy Stock entity or its existing history. New listings use a stable expected `equity:XSTO:<ticker>` identity, native SEK and the existing international collector and daily-history path. Discovery names are local metadata; saved dynamic listings may display their ticker in place of a company name. No new intraday strategy, FX conversion, or Championship participation is introduced.

### Swedish 1D strategy monitoring (b27 development)

Swedish Easy Stock equities have a separate `daily_signal_analysis` payload
and a Sweden group in Signals. It is an experimental, simulation-only
daily-close model, independent of the original crypto/US models and
Championship. No orders, new provider requests, or artificial prices.
Only completed dates strictly before the current Stockholm date enter
the cache (including after today's close); today's close may appear on
the following calendar day if Easy Stock supplies it.

At least 50 real daily closes are required. The last close must be at
most four calendar days old. Within the latest 50 closes, observed
weekday coverage must be at least 90%, with no run exceeding four
unobserved weekdays; holidays are not independently verified. An
unavailable quote or invalid/ambiguous source blocks the signals.
UI also blocks an expired analysis snapshot (45 minutes).
Expected identity and price adjustment remain unverified.

Five strategy signals: RSI14 <=30 / >=70; MACD histogram positive /
negative; five-observed-session return >=2% / <=-2%; EMA20 above /
below EMA50; Combined uses aligned EMA, MACD and momentum direction
with 30<RSI<70 for BUY. Otherwise HOLD; blocked inputs never become
actionable. EMA200 is shown only when 200 closes exist. A signal marked
1D describes the latest completed daily observation, not the live price.
This development does not enable an intraday Swedish model: HA state
update timestamps are not verified exchange observation timestamps.

### Source timestamps (b28 development)

Market cards, index header chips and FX display the last available source
evidence in the configured HA timezone. CoinGecko, Twelve Data and direct
Yahoo use the explicit observed timestamp when provided; Easy Stock shows
its source entity's HA-state timestamp, which does not establish when the
exchange last traded. Full date/time and receipt time are in the tooltip,
with the MarketInsights entity's update time labelled separately. Missing,
future or inconsistent source timestamps are not substituted by the
dashboard render time. Closed markets can show old price observations.
No additional provider calls are made. System provider diagnostics include
commodities.

### Last reported index status

For Easy Stock index snapshots, MarketInsights exposes the source's last
reported state and source HA state-update time separately from the fresh
session assessment. The timestamp is not an exchange quote time. If stale,
the UI keeps the session unknown and may show the last reported state and
its source time as historical context. It does not infer a current market
session, reset the source timestamp on a read, or alter Auto Market Focus.
