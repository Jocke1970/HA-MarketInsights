# Release process

Develop on dev and verify CI. Bump the integration manifest to a new beta version before promoting the tested commit to beta. A push to beta starts Release beta, runs its own compilation and backend tests, validates the manifest version, and creates a GitHub prerelease with generated notes. It never publishes stable releases, moves existing tags, or overwrites existing releases. A manual workflow dispatch on beta is also supported. Existing releases are skipped, so a new beta version is needed for code changes. The workflow token needs contents: write for the publish job; repository or organization policy may restrict it.

Main and stable releases remain deliberately manual. HA runtime and live provider tests are not covered by the current standalone CI.

## 2026.12.0b46 — Signal markers at the last quote

- Allow a recorded signal immediately after the final displayed quote to use that quote as its approximate marker when within the existing 15-minute crypto or 30-minute stock matching limit. Longer delays and incomplete signal transitions remain excluded.

## 2026.12.0b45 — Clearer mini-chart signal markers

- Draw vertical signal lines and compact, unscaled B/S labels above the mini chart. All observed lines remain when markers are close; overlapping labels favor the most recent signal.

## 2026.12.0b44 — Observed mini-chart signal changes

- Show compact Combined BUY/SELL markers on crypto and equity mini charts when Home Assistant Recorder contains successive ready signal snapshots and a nearby observed price. Marker timing is the HA observation, not an order or execution. No historical transitions are invented when Recorder data is missing.

## 2026.12.0b43 — Automatic market sections

- Auto mode collapses markets with confirmed or planned closure and expands active markets. Unknown status remains visible. Manual overrides in Auto last until the market status changes; pinned sections stay expanded.

## 2026.12.0b42 — Easy Stock crypto quotes for MyPortfolio

- Expose existing local BTC-USD, ETH-USD, SOL-USD and ZKJ-USD Easy Stock sensors for MyPortfolio valuation. Ignore unavailable, stale, invalid and ambiguous observations; do not make provider requests.
- Sensor update time is not necessarily the market trade time. Existing sources and historical observations are unchanged.

## 2026.12.0b41 — Planned closures and daily freshness

- Distinguish planned market closures with older Easy Stock data from confirmed provider status. Stale polling or a missed trading session remains visible as stale.
- Swedish daily analysis uses the bundled planned XSTO calendar to identify the previous session across holidays; outside its 2026–2027 range it retains conservative age checks. Today’s daily bar remains excluded. The calendar is a schedule, not proof of actual trading.

## 2026.12.0b40 — Mixed Championship rule candidate

- Add isolated, tested planning rules for a future mixed equities and crypto
  competition, including fixed universe, shared starting cash, 70/30 Buy & Hold
  target and deterministic active-strategy budgets. See [rules](mixed-championship-rules.md).
- Planning only: no mixed trading, persistence, runtime, UI or season activation.
  Existing crypto Championship rules and historical journals are unchanged.

## 2026.12.0b39 — Crypto mini charts

- Crypto mini charts use the same local 24-hour observed series and currency as
  the expanded chart. Per-instrument HA Recorder fallback applies when the local
  series is unavailable or has fewer than two observations; sources are not
  mixed. Tooltips identify the source and gaps remain visible.
- Local reads run with bounded concurrency; no external provider calls are added.
  Check actual mobile and desktop charts in Home Assistant after upgrading.

## 2026.12.0b38 — Local reviewed quote interface

Expose an in-process read-only snapshot of a reviewed MyPortfolio source for local consumers. Only the instrument identifier is passed; transaction data remains in MyPortfolio. Source identity remains user-confirmed but unverified, and the timestamp represents the Home Assistant state update. Existing admin-only HTTP access and source checks remain unchanged.

## 2026.12.0b37 — Reviewed local Easy Stock bindings

- Admin-only reviewed binding to an existing Easy Stock sensor by its HA unique ID. Independent private HA storage and revision conflict protection; no transaction data or provider polling. Revalidate exact symbol and currency, known conflicts and freshness for each read. Changed instrument metadata disables the binding until reviewed again.
- Return the observed price with HA state timestamp and explicitly unverified exchange identity; optionally expose existing completed daily cache points with known exchange timezone, no reconstruction or new requests. Adjustment status is unknown. MyPortfolio consumption and UI remain later stages.
- HA runtime verification of persistence, renaming, error cases and real source behavior is pending. See [MyPortfolio registry API](myportfolio-registry.md).

## 2026.12.0b36 — Local MyPortfolio source candidates

- Admin-only, read-only exact-symbol candidate lookup over existing enabled Easy Stock sensors. Reports separate currency, ISIN, MIC and security-type evidence plus HA state-update age; never treats these as verified exchange identity. Multiple candidates remain ambiguous and all require user confirmation. No provider requests, booking, source binding or Watchlist/Championship changes.
- Existing history ingestion, provider-level identity resolution, interactive import and HA runtime verification remain later steps. See [MyPortfolio registry API](myportfolio-registry.md).

## 2026.12.0b35 — MyPortfolio instrument registry foundation

See [MyPortfolio registry API](myportfolio-registry.md).

- Separate admin-only metadata registry under HA storage, with explicit review, revision conflict detection and inactive instruments. No accounts, quantities, costs or transaction fields accepted. No market-provider calls or changes to Watchlist, Championship, quote history or journals.
- Metadata submitted by a user is not proof of provider identity; matching, acquisition, source switching, analysis and UI are later stages. Runtime and integration interoperability require HA verification.

## 2026.12.0b10 — UI test beta

- Nearest-point chart crosshair with local timestamp and currency.
- Collapsed watchlist and diagnostics, accessible via toolbar buttons.
- Compact observed trend duration.
- Forex prices displayed with four to five decimals across tiles, chart and watchlist.
- Selected instrument polling interval from its coordinator; crypto collection statistics only shown for crypto.
- No changes to trading rules, polling cadence or historical data retention.

## 2026.12.0b11 — Market terminal and strategy laboratory

- Manual recorded-data backtesting, configurable policy, strategy comparison, equity curves and saved reports. Maximum seven days per run, one concurrent run, latest 50 reports listed.
- Dynamic CoinGecko crypto watchlist, up to 20 extra instruments, admin-only changes, separate from Championship. Search and add by provider ID, including ZKJ if available.
- Browser-local Overview visibility and SEK/USD preference; historical charts and trends use recorded values in the selected currency. Missing conversion data stays unavailable. FX pairs retain native currency; analysis and simulations remain SEK-based.
- 24-hour sparklines, collapsed detail charts, scrolling ticker with pause and reduced-motion support. Championship and technical-analysis panels collapsed by default.
- Frontend regression tests and Championship watchlist isolation test; dynamic entity discovery and observation timestamp deduplication.
- HA runtime verification pending: provider search, entity lifecycle, currency history, visual layout and manual backtest. No changes to Championship rules or retention.

## 2026.12.0b12 — Hotfix

- Preserve input focus during HA updates; resolve exact CoinGecko ID when adding watches and expose useful validation errors.
- Skip unrelated HA state updates and preserve ticker animation time across necessary redraws; pause without rerender.
- Full-width sparklines, rounded zero trends, native USD fallback for stocks when synchronized SEK conversion is unavailable.
- HA browser and live ZKJ validation pending. No changes to competition rules.

## 2026.12.0b13 — Index collection backend

- Optional index source: Disabled (default), Easy Stock (local HA entities), or experimental direct Yahoo. Sources are mutually exclusive.
- Discover enabled Easy Stock sensors by registry platform, exact symbol and currency; read every 15 minutes without additional provider calls. Store deduplicated HA-state snapshots separately in indices.sqlite3; never use HA timestamps as exchange timestamps.
- Direct Yahoo backup: 30-minute polling and separate historical 15-minute bars; experimental, not required for Easy Stock.
- Index sensors report points, native reference currency and source diagnostics. No Championship changes.
- Ticker phase fallback on tab redraw. Index frontend, historical API adapter and authoritative trading calendars deferred. HA runtime verification pending.

## 2026.12.0b14 — Global Market Bar

- Discover index sensors, show index points and previous-close changes in global bar, Overview, Indices and ticker. Provider-reported session states, not authoritative calendar.
- Browser-local per-index header/ticker preferences; provider names and polling intervals in section headers, detailed source diagnostics in System.
- Local index charts use active Easy Stock source snapshots (HA state time, not trade time); 30D/1Y uses cached Easy Stock daily series via authenticated local API, dates labelled as exchange dates. No additional Yahoo requests. Direct Yahoo uses real observed timestamps. Intraday backfill and last-session minigraphs remain future work.
- Championship rules and crypto/stock/FX collection unchanged. HA browser and weekday session transitions require runtime validation.

## 2026.12.0b15 — Discovery and watchlist beta

- Graded chart axes, collapsible provider diagnostics and local crypto icon cache.
- Technical signals for watch-only crypto and separately sampled USD equity analysis; coverage gating and explicit missing/stale states. No changes to Championship rules or participants.
- Dynamic NASDAQ USD common-stock watchlist, validated provider identity, eight total Twelve Data instruments including FX.
- Crypto Discovery: top 100 by market cap, hourly cache, six-hour trending, manual admin-only watchlist additions; heuristic screening score, not a trading signal.
- Hardened cache freshness, PNG chunk validation, one icon attempt per cycle, stock budget guard and frontend filtering.
- HA runtime/provider tests remain pending; equity session calendar and external stock history are incomplete. Existing SVG branding is retained; original approved raster branding requires separate asset integration if not included.

## 2026.12.0b16 — Hybrid equity and Discovery beta

- NASDAQ segment MIC validation, exact watchlist MIC persistence, stable internal IDs.
- Crypto Discovery v2 directional scoring, stablecoin/gold-backed exclusions, no added external calls.
- Crypto data-quality diagnostics without relaxing competition continuity rules.
- Optional bounded Stock Discovery and Hybrid daily analysis from existing Easy Stock cache; separate daily and intraday models, no automatic source switching or daily trade signals.
- Shared local Twelve Data request budget and persistent daily scan reservations. Limits are local counts, not guaranteed provider credits. Global budget resets on HA restart; incomplete scan results are discarded.
- Compact Forex chips and market tiles, index duplication removed from Overview, gap-aware sparklines and approved PNG branding.
- Full HA restart required for new static route. Enable Hybrid and Stock Discovery explicitly; configure matching Easy Stock stocks for daily analytics. Browser/HA verification pending. No verified full trading calendar, corporate-action adjustments, fundamental analysis, or broad historical stock scanner. Championship rules and historical quote ledger unchanged; official season remains disabled.

## 2026.12.0b17 — Commodity futures and dashboard refinement

- Hybrid backend and frontend verified in HA b16 for AAPL/MSFT/NVDA/TSLA, each 251 daily observations through 2026-12-07. Responsive analysis panels, progress indicators and separate diagnostics; no strategy changes.
- Read-only gap recovery estimate and one bounded transport/decoding retry (not rate limit or auth). No historical repairs or changed continuity rules.
- Strict local Recorder chart bounds, separated stock/index intraday segments and latest observed session sparklines. Session grouping is a gap-based proxy, not a calendar.
- Compact Championship with backend ranks, period return, season trades/DD and clickable strategy statistics; compact Signals with shared block reasons and presentation-only stale action guard.
- Rounded brand image corners; original asset unchanged.
- Optional Easy Stock commodity futures, eight selectable symbols, native units, separate tab and ticker, Recorder charts; no trading or Championship inclusion. Commodity gap threshold 90 minutes supports initial 30-minute source polling. Index header remains index-only.
- Stock Discovery enabled and cache endpoint verified in HA, live scan and candidate daily supplement pending. Avoid reloads during an active scan; reservations persist but results are in memory.
- Full HA restart and browser refresh recommended after upgrade. New UI and commodity source availability require runtime validation. Official season disabled; main unchanged.

## 2026.12.0b18 — Global Market Intelligence

- A: Persistent Stock Discovery scan progress and last usable result, legacy reservation migration, explicit stale/current status, no repeated reserved requests.
- B: Persistent bounded collection diagnostics with observed/received timestamps, retry and duplicate evidence, shared missing-bucket windows. No gap repairs.
- C: Transactional incremental preseason, immutable decision evidence, compact result projections, exact cumulative statistics, period archives, receipt cursor and canonical digest equivalence. Full audit at restart or suspected historical mutation; normal polls read new receipt suffixes.
- D: Versioned 2027 rule candidate and code hashes, read-only readiness and isolated calendar rehearsal. Official activation remains locked.
- E–F: General market registry; optional local Easy Stock equity monitoring for Sweden, Germany and Japan (nine explicit listings). Native SEK/EUR/JPY, separate daily history, exact symbol/currency checks. No extra provider requests by MarketInsights.
- G–H: Provider-evidence market grouping, Auto/Manual/All and pinned sections; experimental stock attention and stable ordering, separate daily and US sampled profiles. Missing volume and relative strength explicitly excluded.
- I: Eight strategy equity curves from committed valuations, shared calendar periods and explicit missing marks; provisional cutoff excluded, sealed terminal included. Extra existing strategy statistics.
- J: SHA-pinned Node24-native Actions; explicit Node.js 24 and Python 3.13 tests.
- K: Synchronized manifest/card version, System timing and cursor diagnostics, release/HA acceptance checklist.

Back up HA and the MarketInsights data before upgrading. Full restart and browser refresh required. Existing data schemas gain additive tables and triggers; first startup performs migration and catch-up, not a deletion or reset. Do not remove historical databases or manually edit the ledger. Runtime acceptance and Pi performance/storage measurements pending. Exchange calendar, full exchange/type identity validation, synchronized international SEK conversion, full-year curve paging and stock attention calibration are deferred. Official Championship 2027 remains disabled. No main promotion until acceptance.

## 2026.12.0b19 — Bucket-aware crypto collection hotfix

- Reproduced 2026-12-12 shared missing UTC quarter 14:00–14:15: the successful 14:00:46 UTC poll received observation 13:58:38 UTC, creating two observations in the preceding quarter and none in the target quarter.
- For the configured 15-minute interval, one UTC schedule at :05/:20/:35/:50 replaces drift-prone relative scheduling. Initial setup refresh remains immediate; skip a scheduled poll if a complete current-quarter snapshot is already collected. Other configured intervals unchanged.
- At most one extra live request for transport/decode failure (5 seconds) or missing current-quarter SEK observations (60 seconds), only within the original quarter and with deadline margin. Shared local rolling cap eight extra attempts per 24 hours, across integration reloads; resets on HA restart. This is not a provider quota counter. No retry after an initial auth or HTTP 429 error. Preserve valid first-response observations if the second request fails; store all real SEK observations and select newest live price with matching USD.
- Diagnostic poll_end bucket_recovery includes target, missing instruments before/after, retry reason/status/failure. No interpolation, time reassignment, ledger reset or changes to frozen rules, 96/96 gate, receipt processing, official lock, or other collectors.
- Full HA restart and browser refresh. Verify UTC schedule and no duplicate scheduled polling, bucket diagnostics, retry budget, existing sensors and normal Championship delta mode. A preexisting gap must age out naturally. Actual HA scheduler and provider behavior remain acceptance tests; five-minute offset is a mitigation, not a guarantee.
- Cosmetic changes deferred.

## 2026.12.0b20 — UI & UX polish

- One compact Market Focus / Stock Focus toolbar; icon for existing manual-override reset, expandable information preserving provider-only and attention-not-signal caveats. Stock controls only when stocks are present.
- Country flags alongside accessible market names; compact instrument tiles capped at 250px, left aligned, responsive grid. Expanded groups with one or two instruments can share a row on wide screens; three or more span the row. Full-width selected detail chart retained.
- Mini-chart colour follows first-to-last visible observation for every category (flat neutral); previous-close percentages keep their own reference and colour.
- Remove redundant Championship expander from Overview and Crypto; full Championship workspace remains, Technical Analysis remains an expander.
- Persistent preseason label follows backend mode; catch-up progress uses actual season-table start, calculated cutoff and target. Missing/invalid timing shows progress without fabricated percentage.
- No backend, collector, persistence, strategy, frozen rules or official activation changes. Frontend regression tests and version sync; HA desktop/narrow layout and click behaviour remain runtime acceptance tests.


## 2026.12.0b21 — Local history, session charts and Watchlist

- Read-only local SQLite history (24H/7D/30D/1Y), strict instrument/currency
  allowlist, actual observation/receipt timestamps and bounded hourly
  projection for longer windows; explicitly labelled Recorder fallback.
- Calendar/reference trading-time axes, visible missing/unknown/off-reference
  gaps and aligned crosshair. No verified holiday calendar, synthetic prices
  or new extended-hours feed.
- Cache-only completed Easy Stock daily series for supported hybrid USD
  equities, indices and opted-in international equities. Reference weekdays
  are not a holiday calendar; adjustment and exchange/type identity remain
  unverified. Cache misses use the labelled fallback.
- Separate insert-only CoinGecko USD chart cache starting with this beta;
  no reconstruction of earlier USD prices. Causal historical USD/SEK conversion
  only where a prior sufficiently recent rate was known at the stock receipt;
  missing matches are omitted. Coverage describes actual stored observations,
  current-cadence UTC buckets or reference weekdays, not forecast confidence.
- Compact responsive market groups and consistent provider-evidence status;
  prominent Crypto/NASDAQ search, watchlist capacity, remembered instrument
  type, and authoritative save confirmation during HA reload.
- No changes to existing scheduling/provider budgets, frozen rules, original
  quote ledger schema, backtesting, signal eligibility, Championship evidence
  or official activation. Existing stored data are not purged or migrated.
- Full HA restart and browser refresh required. See the [b21 HA acceptance
  checklist](b21-acceptance.md); real HA/provider behavior and browser layout
  remain unverified. Stable promotion and official activation stay locked
  behind separate acceptance and approval gates.


## 2026.12.0b22 — Signal badges and anchored detail charts

- Filled green BUY and red SELL badges for ready combined crypto and stock
  signals in market tiles and Signals headers. HOLD and unavailable/blocked
  states remain neutral outlines; trend colours and strategy logic unchanged.
- Move the selected instrument's full-width chart, support panel and technical
  analysis directly below its market group, even after Market Focus reorders
  groups. Header-only Forex charts appear above the groups; explicitly collapsing
  the selected group closes its detail. No changes to history or polling.
- Browser/HA acceptance: check BUY, SELL and neutral states in Overview and
  Signals; select one crypto, one stock, an index and an FX header chip,
  switch selections and close/collapse the chart. Verify period, currency,
  crosshair, diagnostics and compact/mobile layout. Restart HA and hard
  refresh so the frontend and integration versions match.
- UI-only beta, with no change to strategy rules, data stores, provider
  schedules or official Championship activation.

## 2026.12.0b23 — Data Gap Recovery

- Experimental crypto monitoring preserves the fixed 24-hour window with real
  observations only: at least 92 of 96 completed 15-minute buckets, at most
  four isolated gaps, adequate initial history and a fresh latest observation.
  Consecutive gaps, inadequate coverage or stale input fail closed.
- Time-aware EMA/MACD and RSI, exact 60-minute momentum reference, and
  provisional market/risk scores; missing momentum blocks Combined and
  Momentum. Observed drawdown is a lower bound, not a reconstruction.
- Clearly labelled DEGRADED monitoring signals and actual coverage in market
  tiles, Signals and Technical analysis, separate from the strict model.
- No changes to quotes, collection schedules, API budgets, persistent
  Championship decisions, official rules/activation or existing HA score sensors.
- HA restart and browser refresh required. Verify real runtime coverage,
  stale behaviour and recovery; experimental model still needs historical
  comparison. See [gap recovery](gap-recovery.md).

## 2026.12.0b24 — Adaptive Observation Window

- Experimental crypto monitoring selects the latest 96 actual completed
  15-minute observations within 120 buckets (30 hours), expanding from 24
  hours only as needed. Up to 24 gaps, with at most four consecutive missing
  buckets; insufficient history or missing/stale latest quote blocks signals.
- Distinguish sample count from time coverage. Compact Signals cards show
  period, gaps, coverage and experimental/Championship-blocked status;
  detailed strict-window recovery remains in Technical analysis diagnostics.
- No synthetic quotes, additional provider calls, history migration, changes
  to existing score sensors, official rules or Championship activation.
- Risk and drawdown use the actual adaptive horizon; coverage is data quality,
  not forecast confidence. Historical comparison and live HA verification
  remain pending. Restart HA and hard refresh after update.

## 2026.12.0b25 — Scheduled refresh grace

- Fix premature adaptive monitoring signal expiry at a quarter boundary,
  before scheduled crypto collection at quarter +5 minutes.
- Allow only the immediately preceding verified snapshot during the first
  seven minutes of the new quarter. Retain the 30-minute quote and
  computation age limits, aligned cutoff validation and backend blocks.
  Display Awaiting refresh during grace; no extra provider requests.
- Regression tests reproduce the 12:02 scenario, age expiry, grace expiry,
  missing backend quote and new snapshot. Existing opted-in Swedish
  Easy Stock equity monitoring remains unchanged.
- No changes to history, collection, analysis calculations, Championship
  rules or official activation. HA runtime acceptance of the refresh fix
  remains pending; restart and hard refresh after updating.

## 2026.12.0b26 — Swedish local Watchlist

- Separate Sverige / Stockholm Watchlist tab, with local search by ticker
  or name across enabled Easy Stock sensors. Requires an unambiguous .ST
  symbol and SEK currency; exchange and missing security-type metadata are
  not independently verified. Not an exchange-wide search.
- Persist add/remove selections in integration options, up to 20 Swedish
  listings including the original five; preserve DE/JP selections, existing
  US and crypto watchlists, and the Twelve Data budget. International
  equities must be enabled. Removing a selection does not delete its source
  entity or history.
- Reuse stable expected listing identities, international collection and
  daily history. No new intraday strategy or participation in Championship.
- Restart HA and hard refresh after updating. Verify existing Swedish
  stocks, local search/add/remove, Overview selection and daily charts on
  HA; live runtime acceptance is pending. See [market status](market-status.md).

## 2026.12.0b27 — Swedish daily-close strategy monitoring

- Separate Swedish 1D strategy analysis using existing Easy Stock completed
  daily closes, with Combined, RSI, MACD, Momentum and EMA Trend signals.
  Show filled BUY/SELL and neutral HOLD badges marked 1D and a dedicated
  Sweden signals group. No intraday signal or orders.
- Require 50 real observations, recent weekday coverage >=90%, at most
  four consecutive absent weekdays, a close at most four calendar days
  old and a valid quote source. Block stale, missing and invalid inputs;
  UI expires cached snapshots after 45 minutes. Calendar, listing identity
  and corporate-action adjustments are not independently verified.
- No added provider requests, synthetic quotes, changes to US or crypto
  strategies, Championship rules or official activation.
- Restart HA and hard refresh. Verify Swedish cards, daily technical
  analysis, Signals and unavailable/warming-up status in HA. Live
  acceptance remains pending. See [market status](market-status.md).

## 2026.12.0b28 — Championship comparison and source timestamps

- Read-only comparison of committed preseason strategy valuations, including
  returns versus Buy & Hold and Cash Only, observed drawdown and experimental
  daily volatility and Sharpe. Risk metrics require at least 14 common 24h
  returns and 90% coverage; risk-free rate assumed zero. Missing values are
  not interpolated and partial drawdown is a lower bound.
- Display source observation or Easy Stock HA-state timestamps, with receipt
  and entity-update timestamps in tooltips. No additional provider requests.
- Existing Championship rules, rankings and official activation are unchanged.
  Restart HA and hard refresh; visual and live-data acceptance remains pending.
  See [comparison details](championship-comparison.md).

## 2026.12.0b29 — Source timestamp summaries

- Source timestamps move from individual market cards and instrument chips
  to the top category status chips, including a new Forex chip. The category
  shows the observed time or range and missing count; the tooltip retains
  per-instrument source, receipt, and MarketInsights entity-update timestamps.
- Easy Stock HA-state update times are not exchange observation timestamps;
  mixed timestamp types are labelled. No changes to data sources, polling,
  watchlist limits, Championship rules or official activation.
- Restart HA and hard refresh. Verify timestamp ranges, missing data and
  layout on desktop and mobile in HA; live visual acceptance remains pending.

## 2026.12.0b30 — Compact status and gap research

- Compact source-status dots on mobile and desktop open source and timestamp
  details; colour indicates value availability, not guaranteed freshness.
- Easy Stock index sensors expose last reported session and source HA update
  time separately; stale session evidence stays unknown.
- Add tests documenting strict Championship gap handling and an isolated
  observed-sample research candidate. The candidate is not connected to
  the API, simulation, live signals or Championship execution.
- Championship rules, official activation, data sources and watchlist limits
  remain unchanged. Restart HA and hard refresh; mobile and desktop visual
  acceptance and live index source behaviour remain pending.

## 2026.12.0b31 — Read-only preseason transactions

- Add authenticated, read-only paged API for committed simulated preseason
  fills by strategy and period. Pages scan at most 96 committed intervals;
  provisional and terminal preview fills are excluded. Report cutoff changes
  require restarting pagination. No transaction UI yet.
- Keep source-status details in a bounded scrollable overlay instead of
  expanding the header.
- No changes to Championship rules, official activation, stored trades,
  provider collection or watchlist limits. Restart HA and hard refresh.
  Validate the API against live HA data and inspect the overlay on mobile
  and desktop; visual and HA runtime acceptance remain pending.
  See [transaction history](championship-transactions.md).

## 2026.12.0b32 — Championship transaction details

- Show committed simulated fills per strategy and selected Championship
  period, including execution time, instrument, side, quantity, execution
  price, gross, fee and cash delta. Bounded automatic page scanning and
  explicit older-page continuation use the existing read-only b31 API.
- Empty pages are not mistaken for an empty period while earlier pages remain;
  changed report cutoffs require a reload and stale responses are discarded.
- No changes to the execution engine, competition rules or official activation.
  Restart HA and hard refresh. Test actual preseason trades and mobile layout
  in HA; UI runtime and visual acceptance remain pending.
  See [transaction history](championship-transactions.md).

## 2026.12.0b33 — Planned market hours

- Show planned regular equity sessions and a countdown in market headers for
  Sweden, USA, Germany, UK, Japan and Hong Kong. Exchange breaks and scheduled
  short sessions are included; times use the Home Assistant timezone.
- Keep provider-reported instrument status separate. Calendar data is a finite
  2026–2027 snapshot and cannot account for emergency closures or later changes;
  outside its coverage the UI does not guess. US means NYSE, not VIX.
- See [exchange schedule](exchange-schedule.md). Verify real Home Assistant
  display on mobile and desktop before beta promotion.

## 2026.12.0b34 — Readability

- Increase small text across the dashboard, including market headers, status,
  chart labels and supporting information. Verify layouts on mobile and desktop.

