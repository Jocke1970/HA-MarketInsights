# b17 gap recovery
The b16 HA snapshot showed 95/96 observed crypto buckets but 56 contiguous. One shared missing bucket is consistent with restart or collection interruption, not proof of cause. Fixed 96 contiguous completed buckets and point-in-time replay remain unchanged. No backfill or synthetic prices, no retrospective strategy decisions. Diagnostics report earliest possible recovery boundary assuming each next completed bucket is observed; further gaps move it. One live retry after five seconds for CoinGecko request/decoding failure only, not auth or rate limit; successful retry uses real provider timestamps. Does not recover downtime, provider timestamp duplicates, or missing historical buckets. Poll interval unchanged. HA runtime verification pending.

## b18 stage B: persistent collection evidence

An independent, bounded `market_insights/collection_diagnostics.sqlite3` stores runtime-start, poll-start and poll-end events for crypto SEK collection. A runtime ID identifies coordinator initialization (including reload, not proof of HA restart). Each poll has a unique ID, UTC start/end times, configured coin IDs, retry timestamps, outcome and failure stage. Successful writes record observed and received timestamps and exact inserted/duplicate results from the quote transaction; missing provider coins are explicit. Interrupted polls can remain without a terminal event. Diagnostics failures do not block quotes or strategies. No credentials, raw provider payloads or additional requests; events retain seven days with a 10,000-event cap. Database timestamps are UTC.

Authenticated GET `/api/market_insights/collection_diagnostics` returns the last 48 hours of event evidence and shared absent completed 15-minute buckets in the latest 96-bucket window for currently configured crypto IDs. This is read-only, no inferred repair; historical active universes may differ. Events are correlation evidence, not proof of the cause of a missing bucket. A provider observation can arrive after its bucket ends; diagnostics use the existing quote ledger as of the query time. Absence of events before deployment is not evidence of outage. No changes to poll interval, retry rules, signal continuity, historical prices or Championship.

## b19: aligned live collection
For 15-minute crypto polling, schedule UTC :05/:20/:35/:50 using HA's UTC time-change listener, not relative refresh timers. Immediate setup/manual refresh remains supported. A successful current-quarter snapshot suppresses a redundant scheduled refresh; a busy refresh is not overlapped. Listener is removed on entry unload; entry-managed background task is lifecycle-bound. Non-15-minute options retain the original coordinator interval.

If initial observations do not cover the target UTC quarter, wait 60 seconds and fetch once more, if the original quarter has sufficient time for the HTTP timeout plus margin. The existing transport/decode retry (5 seconds) shares the one-extra-request allowance. Eight extra attempts per rolling 24 hours in HA memory (including failed requests, shared across entry reloads; resets on HA restart). Provider quota is not measured. An initial auth/rate-limit failure is not retried. Preserve original real quotes when recovery is unsuccessful. Store all real SEK observations using insert-only identity; live SEK and USD are matched by receipt. Diagnostic evidence records target_bucket, initial_missing_bucket_coins, remaining_missing_bucket_coins, retry_reason, retry_status and retry_failure if applicable. No historical repair or change to Championship decisions.

## b23: gap-aware monitoring (experimental)

The 2026-12-20 HA snapshot reported 95/96 observed crypto buckets but only 16 consecutive observations following one shared missing bucket. Keep the 96 completed UTC quarters (24 hours), use real observations only, and allow at most four isolated missing buckets (at least 92/96, 95% nominal coverage). Require initial history, the latest completed bucket and an observation received and fresh at decision time. Adjacent gaps, insufficient coverage or stale input fail closed.

The independent `crypto-monitor-0.1.0` model uses elapsed-bucket EMA/MACD decay and time-weighted observed RSI changes. Momentum requires an actual quote at the exact 60-minute bucket; otherwise Combined and Momentum are blocked. Volatility uses adjacent observed returns only, largest observed net move includes gap-spanning moves, and observed drawdown is a lower bound. Bollinger requires 20 consecutive buckets; EMA200 is unavailable in this fixed window. Scores use provisional existing nominal weights, not calibrated predictions or confidence. The supplemental model is published only while strict quality reports data gaps, and explicitly labelled experimental/monitoring-only in Overview, Crypto, Signals and Technical analysis. Stale or unavailable prices cannot produce a current monitoring signal. No synthetic price, quote history modification, provider request or retrospective trade.

Strict sensor scores, strategy decisions, backtesting, Championship execution, standings, rules and official activation remain unchanged. Stable promotion remains gated by HA acceptance and explicit approval. Synthetic regression cases compare complete windows to the frozen model and exercise the observed gap shape, but are not an empirical performance backtest. Live HA acceptance and historical comparison remain pending.

## b24: adaptive observation window

Supersedes the experimental b23 fixed-window fallback only. Select the most
recent 96 distinct real completed UTC 15-minute buckets from at most 120
quarters (30 hours). Expand from 24 hours only as necessary to reach 96;
never select an older substitute beyond the cap, invent a quote, or
double-count a duplicate. At most 24 missing buckets in 30 hours are
permitted, with a provisional guard of at most four consecutive missing
buckets (one hour unobserved). Fewer than 96 observations or a missing/stale
latest completed bucket fail closed. Thus 96 observations in 100 buckets
means 100% sample completion but only 96% time coverage over 25 hours.
Report both, with the strict 24-hour quality shown separately. The coverage
percentage is a data-quality measure, not a probability of a profitable signal.

Version crypto-monitor-0.2.0 retains elapsed-bucket smoothing, exact 60-minute
bucket reference, observed adjacent-return volatility and gap-spanning net moves.
Observed drawdown and risk now span the actual adaptive horizon; they are not
directly comparable to a fixed 24-hour score on degraded data. Long-gap
unobserved volatility remains unknown. No adjustment of actual chart times,
provider calls, history persistence, existing score sensors, official rules or
simulation execution. Complete 24-hour windows still use the existing strict
model in the UI. The test corpus is synthetic; no empirical historical
performance comparison or live HA acceptance yet. Stable promotion remains gated by HA acceptance and explicit approval.
Compact Signals cards display the adaptive period, gap count, coverage and
experimental/strict-blocked status; strict recovery details are in Technical analysis diagnostics.

## b25: scheduled refresh grace

b24 rejected otherwise valid monitoring snapshots immediately at each UTC
quarter boundary, despite aligned collection running at quarter +5 minutes.
The UI now permits the immediately preceding verified adaptive snapshot
during the first seven minutes of the next quarter (scheduled poll plus
two minutes), only while both observed quote and computation remain at
most 30 minutes old. The snapshot's cutoff must match its own computation
quarter. It is labelled Awaiting refresh during grace; the existing minute
timer updates the display without additional API calls. Explicit backend
missing/stale/blocked status, unavailable price, older snapshot, or expired
grace still blocks. No change to collection, monitoring calculations,
or strict Championship eligibility.

## Championship gap characterization (development)

The 2027 candidate's frozen policy requires 96 contiguous completed
15-minute buckets per crypto instrument. A single missing bucket blocks
new signals for that instrument until 96 subsequent complete buckets are
available (24h assuming no further gaps); existing older observations are
preserved but do not count as contiguous. Cash-only remains HOLD; Buy & Hold
and Random are subject to the same strict readiness gate as other strategies.
Other instruments are assessed separately.

Pending BUY/SELL intentions created before a gap are a distinct case:
a subsequent qualifying fresh quote may fill a still-valid pending intention
even when the strict decision on that tick is blocked. Pending expiry is
30 minutes and matching uses actual quote timestamps. Position valuation also
requires fresh actual marks; missing marks produce unavailable equity,
not zero. A blocked signal does not by itself mean the entire Championship
or existing positions are deleted.

Characterization tests exercise the gap recovery boundary and the pending
fill ordering; they use synthetic data and do not establish impact in a
live run. No frozen rules, signals, execution, stored history, ranking or
official activation are changed. The adaptive monitor remains display-only.

## Observed-sample comparison candidate

Research-only pure function `analysis.observed_candidate.compare_candidate`
uses the latest 96 actual completed observations within 120 buckets and
the existing monitoring window's fresh-last and at-most-four-consecutive-gap
guards. It computes the original nominal indicator and score formulas in
observation order; a single gap, including one at the four-observation momentum
reference, does not independently block any of the five candidate signals.
No quotes or timestamps are fabricated.

The meaning changes when gaps exist: four observed intervals can span more
than 60 minutes, and EMA/RSI/MACD treat observations as equally spaced;
volatility and maximum movement include net returns across gaps as single
observed moves. Intrabar excursions are unknown and observed drawdown is
a lower bound. Scores are provisional, not validated or guaranteed robust.

Synthetic tests compare the candidate with the frozen strict model on one
gap-free series, characterize a single missing bucket in the momentum
reference, and exercise stale latest and a five-bucket consecutive gap.
They do not measure profitability or reproduce live history. The candidate
has no API, persistence, execution or Championship integration. Promotion
would require separate evidence and approval of changes to the frozen rules.
