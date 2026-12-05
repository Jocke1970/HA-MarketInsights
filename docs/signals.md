# Signal Engine v1.0.0 (unreleased)

Eight deterministic simulation strategy prototypes use the same point-in-time SEK crypto quote data. Combined uses Market Score >=65 with Risk Score <70 for BUY and score <=35 for SELL; RSI uses <=30 / >=70 as contrarian thresholds; MACD uses histogram sign; Momentum uses +/-1% over four bars; Trend uses EMA20 vs EMA50; Buy & Hold emits an entry intent; Random uses stable SHA-256 over version, instrument, currency, source and completed UTC bucket; Cash Only always holds.

All non-cash strategies require fresh quotes and 96 contiguous completed 15-minute buckets. Missing or stale data yields BLOCKED. No signal is an executed order. Buy & Hold must be limited to a single allocation by the future portfolio engine. Persistent repeated BUY/SELL intents must not cause unconditional repeated orders; execution must check holdings, allocation, costs, and subsequent eligible prices. No real trading.

The separate signals.sqlite3 ledger under the integration data directory is append-only through the application API, with run ID and one decision per strategy version/instrument/source/currency/bucket. Duplicate writes retain the original. Each payload includes rule reason, model version, input digest, exact source quote evidence, indicator and assessment breakdown, and timestamps. Use distinct run IDs for development, backtests and official seasons. This is not a tamper-proof external audit log.

Thresholds are provisional, not validated predictions. Only Combined has a high-risk buy filter in this prototype; other strategies are deliberately distinct benchmarks. No HA coordinator wiring, portfolio execution, season scheduler or release is included.
