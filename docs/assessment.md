# Experimental Market Score and Risk Engine v1.0.0

Unreleased, crypto-first, fixed 15-minute completed observations. Both scores require 96 contiguous closes (24 hours of buckets). The scores are independent: direction is not safety or probability of profit. Risk measures only observed price variability, not liquidity, counterparty, operational, currency or fundamental risk. Zero risk score does not mean risk-free.

Market Score: EMA20/50 separation 35%, MACD histogram normalized by price 25%, four-bar momentum 25%, RSI direction 15%. Direction transforms use tanh with heuristic scales 1%, 0.25%, 1% respectively. RSI is interpreted as momentum, not a contrarian entry signal. Bearish <=35, bullish >=65, neutral otherwise.

Risk Score: per-bar log-return population volatility 45% (1% saturation), window drawdown 35% (10% saturation), largest absolute log return 20% (3% saturation). Low <35, medium 35–<70, high >=70. No annualization. Thresholds and weights are provisional and must be evaluated using out-of-sample backtesting, not tuned on the official season.

Each assessment includes model version, status, observation count, window coverage and component values, weights and contributions. Missing, stale, future or noncontiguous input produces no scores. Coverage is data availability, not confidence. The existing series builder must be used with point-in-time SQLite data; direct callers must supply already completed, known observations. No signal generation, HA wiring or release yet. Equities require exchange-calendar-aware series and separate calibration.
