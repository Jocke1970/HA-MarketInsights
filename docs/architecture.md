# Architecture

Provider adapters → normalized quotes → storage → analysis → signals → simulated execution → HA entities.

Use UTC for quote and execution timestamps; Europe/Stockholm for calendar-year reporting. Base currency SEK; preserve original currency and timestamped FX rates. Never infer a missing price or timestamp. Block simulated trades on stale data. Keep development, backtesting and official seasons separate. No real trade execution.

Store runtime data under the HA config directory in market_insights/; no root CSV files. SQLite schema migrations and provider rate limits are required before release. First official season begins 2027-01-01; initial capital 10000 SEK per strategy. Closed markets execute only at an eligible subsequent quote, never at a future price known at signal time.

## Market-specific analysis and on-demand history (accepted direction, 2026-12-05)

MarketInsights owns analysis, decisions and simulated results; providers own historical market data. Historical requests must be independent of live polling and must not silently become live observations.

| Market | Live collection target | Analysis modules |
|---|---|---|
| Crypto | 15 min, 24/7 | Technical; optional sentiment/on-chain later |
| Stocks | 15–30 min during exchange sessions | Technical and fundamental |
| Forex | 30 min during trading week | Technical and macroeconomic |
| Indices | 15–30 min during relevant sessions | Technical and market breadth/macro |

Intervals are targets, subject to provider capabilities, quotas, exchange schedules and delayed quote availability. Closed sessions are not missing observations. Preserve native currency, timezone, exchange calendar, corporate actions and FX provenance; do not imply adjusted and unadjusted series are interchangeable.

### Provisional analysis cache policy

Crypto: 7 days at 15 min, 90 days hourly, 365 days daily. Stocks: 14 calendar days at 15 min, 90 days hourly, 365 days daily. Fundamental data: target up to five years or 20 quarterly reports, subject to provider coverage and point-in-time publication dates. Forex/index policies remain open. These are configurable working targets, not implemented retention limits or required downloads. Fetch only the needed range and resolution. Never manufacture higher-resolution observations from lower-resolution data.

On-demand provider requests should identify instrument, native currency, time range, actual resolution, source and adjustment semantics. Cache keys must distinguish those properties. Return explicit coverage and errors; never promise history beyond provider limits. Default temporary history-cache TTL proposal: 24 hours, independent of analysis working-set retention.

### Integrity and migration gate

No automatic deletion of live quotes until the incremental championship engine persists decisions, pending intents, fills, valuation snapshots, checkpoints and sufficient reproducibility evidence. The current preseason replay depends on retained quotes. Imported historical data must remain isolated from live decision evidence, and official results must not be retroactively rewritten. Historical backtests use explicit data provenance, availability assumptions and independent run identities. Save immutable input snapshots or equivalent sufficient evidence for reproducible archived runs.

### Development sequence

1. b8: provider-independent historical data contract, capability and resolution validation, CoinGecko historical adapter and tests; no destructive migration.
2. b9: on-demand history cache, authenticated HA frontend interface, date ranges and coverage in Terminal.
3. b10: backtest UI with explicit historical data assumptions and supported intervals.
4. Incremental championship persistence and replay-equivalence tests before enabling any retention policy or official season.
5. Stock, Forex and Index engines with verified data sources, market calendars, corporate actions and market-specific assessment; separate championships only after rules and validation are agreed.

Parallel UI backlog: approved branding, overview refinement, chart axes/tooltips, signal readability, championship visuals, diagnostics panels, separate mobile edition. Follow dev → beta → main; release only after appropriate tests. Roadmap is provisional and may evolve.


### b21 chart projection boundary

The live quote ledger remains the simulation/analysis evidence store. The
authenticated local chart endpoint projects real observations read-only; long
windows select the last observed quote in occupied UTC hours and do not render
invented gaps as observations. Chart-only CoinGecko USD receipts are persisted
separately in `chart_currency.sqlite3`, using paired native-currency receipts,
without primary ledger or receipt journal changes. Historical USD-equity SEK
projections use a prior observed FX rate received by the original equity receipt.
Completed Easy Stock exchange-date prices are read from the validated existing
cache; adjustment and exchange/type verification remain incomplete. None of
these chart projections or caches are analysis/Championship input. For exact
semantics and HA acceptance see [local history](local-history.md).
