# Committed preseason trade history

Authenticated GET /api/market_insights/championship_trades exposes read-only,
already committed filled simulated executions for the active persistent
preseason. It does not expose real broker trades or change the competition.
Filter with strategy (combined, rsi, macd, momentum, trend, buy_hold,
random or cash_only; default buy_hold) and period (day, week, month or
season; default season). It returns actual recorded execution fields,
decision and quote times and the interval in which the execution was
committed. Fees, quantities and amounts are stored decimal strings.

Each page scans at most 96 committed quarter-hour intervals backwards.
Pages may be empty even when earlier fills exist. If next_before is not
null, pass it as before together with the returned report_as_of as as_of.
The period and strategy must remain the same. If the current report cutoff
changes, the endpoint responds 409; restart pagination using a fresh
first page. Only committed interval projections before the report cutoff
are included; provisional/terminal preview fills are excluded. The response
indicates page bounds and cutoff. Read-only SQLite, run identity checks,
interval continuity, projection digests and evidence links prevent silent
partial output on missing or corrupt projections.

No UI is provided yet. HA runtime verification and actual historical
comparison remain pending. A filled order is simulated, not financial advice.

## Strategy detail UI (development)

Selecting a strategy in Championship opens its statistics and simulated
filled transaction history for the selected period. The view requests up to
16 bounded interval pages per action or stops after at least 50 fills; an
explicit "Visa äldre" continues. Empty recent pages are not treated as an
empty period while older intervals remain. It shows simulated timestamp,
instrument, side, quantity, execution price, gross, fee and cash delta in
SEK. Loading errors and changed report cutoffs require a reload; stale
responses are discarded when changing strategy or period. Only committed
fills are shown, so period statistics including provisional evidence can
differ. Real HA/browser and mobile acceptance remains pending.
