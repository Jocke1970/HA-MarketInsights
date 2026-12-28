# Mixed Championship — rule candidate 0.1.0

This is a candidate and a set of pure planning helpers, not an enabled season,
not a live Championship integration, and not a broker or order interface. All
trading is simulated. The existing crypto-only competition and its committed
preseason, official candidate, journals, fingerprint and rankings remain intact.

## Universe and start

- Freeze the active configured US and Swedish equities at the season boundary,
  plus the configured core Championship cryptocurrencies. New watchlist entries
  do not silently change a running season. A candidate snapshot records source,
  market and instrument identity; a symbol or HA state alone is not proof of the
  intended security or its listing. FX pairs are not competitors.
- The season can be scheduled at local midnight, but actual competition starts
  only once all required equity markets are confirmed open together and all
  included assets have eligible current quotes and causal SEK conversion. Show
  scheduled start and actual competition start separately. No partial portfolio
  or retrospective execution when the opening requirement is unavailable.
- At the same actual start, each strategy has SEK 10,000 cash, zero positions,
  and the same frozen universe. Cash Only remains all cash. Buy & Hold initiates
  its benchmark then; active strategies act only on their own signals. No real
  orders or interaction with MyPortfolio holdings.

## Allocation and comparable strategies

- Buy & Hold budgets 70% to equities and 30% to crypto, splitting each class
  equally by instrument. Each budget includes simulated fees and slippage.
  Integer cents are divided deterministically by sorted instrument identity.
  The initial split is a target, not a cap: transaction costs, rounding and
  price changes may prevent exact weights. No automatic rebalancing or selling.
- The existing combined, RSI, MACD, momentum, trend and deterministic random
  strategies may choose any supported asset class based on their signals. There
  is no 70/30 limit. For a new position, budget at most 20% of the strategy's
  current fully valued equity, including costs. No leverage or short selling;
  never spend unavailable cash. Already-held assets are not topped up. Gains
  can take an existing position above 20%; do not force a sale to restore it.
- For simultaneous executable buy signals, split the available cash equally in
  cents among eligible new positions, subject to the 20% cap. Distribute cent
  remainders in stable instrument order; unallocated cash stays cash. Avoid
  using source ordering or arrival ordering to favor one class. If each equal
  share is below the minimum trade, none of those simultaneous buys is placed.
- The existing simulated cost policy is the starting candidate: 10 bps fee per
  side, 20 bps total spread (half per side), SEK 50 minimum purchase, exact
  decimal accounting and fractional units. Fees and spread apply equally to
  Buy & Hold and active strategies. These are simulation assumptions, not broker
  quotations. Dividend, split and other corporate-action policy must be decided
  and tested before official use; never assume adjusted prices are verified.

## Signals, trading and valuation

- Preserve each market's documented signal horizon: crypto 15-minute observed
  data; sampled US equities and Swedish completed-day signals retain their
  existing separate model, readiness and source labels. Avoid forward-looking
  data; a completed-day signal cannot use the same day's unfinished candle.
- An equity fill requires confirmed open regular trading and eligible fresh
  quote and FX evidence. Calendar schedules describe expected sessions and do
  not prove actual market status. Unknown, stale or ambiguous evidence blocks
  that asset. Crypto is continuous but still needs a fresh verified quote.
  Decision and execution must be distinct; do not fill a signal at an earlier
  or already-observed quote. Record skipped and expired intents.
- USD assets must be converted using a known USD/SEK observation available by
  the decision/valuation time. Record price, FX source, time and receipt time;
  never use later FX to rewrite earlier results. Market holidays and weekends
  need an explicit policy for the latest verified close and FX, distinct from
  trading eligibility. An unknown mark is not zero and must not yield a fake
  full portfolio value or leaderboard. Source/session/FX failures must not
  erase holdings or block unrelated instruments unnecessarily.
- All rankings compare the same actual boundaries and cost assumptions.
  Preserve transaction, decision and valuation evidence and isolate the new
  season from legacy crypto-only journals. A corrected run cannot silently
  rewrite existing results. Report source, status, missing data and basis.

## Implementation boundary

`mixed_championship_rules.py` contains a testable, isolated rule candidate:
immutable universe, initial cash, benchmark targets, equal buy budgets, and
opening evidence guards. Opening flags are assertions supplied by the caller,
not independently verified exchange status, identity or FX data. This module
is not wired to Home Assistant and performs no fills, signal evaluation,
valuations, persistence or UI. Nothing in it activates or starts a season.

The remaining work includes stock quote/source identification and persistence,
market-aware execution and valuation (including holidays, FX and corporate
transactions), snapshot immutability, mixed strategy adapters, replay and
restart/recovery, result/transaction API and UI, full equivalence/integration
and live HA tests. Swedish Easy Stock identity and timestamp kind are currently
not independently verified. Do not silently relax the opening guard to promote
this candidate. Review strategy sizing, benchmark, data policy and readiness
before authorizing official activation.
