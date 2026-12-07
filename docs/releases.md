# Release process

Develop on dev and verify CI. Bump the integration manifest to a new beta version before promoting the tested commit to beta. A push to beta starts Release beta, runs its own compilation and backend tests, validates the manifest version, and creates a GitHub prerelease with generated notes. It never publishes stable releases, moves existing tags, or overwrites existing releases. A manual workflow dispatch on beta is also supported. Existing releases are skipped, so a new beta version is needed for code changes. The workflow token needs contents: write for the publish job; repository or organization policy may restrict it.

Main and stable releases remain deliberately manual. HA runtime and live provider tests are not covered by the current standalone CI.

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
