# Architecture

Provider adapters → normalized quotes → storage → analysis → signals → simulated execution → HA entities.

Use UTC for quote and execution timestamps; Europe/Stockholm for calendar-year reporting. Base currency SEK; preserve original currency and timestamped FX rates. Never infer a missing price or timestamp. Block simulated trades on stale data. Keep development, backtesting and official seasons separate. No real trade execution.

Store runtime data under the HA config directory in market_insights/; no root CSV files. SQLite schema migrations and provider rate limits are required before release. First official season begins 2027-01-01; initial capital 10000 SEK per strategy. Closed markets execute only at an eligible subsequent quote, never at a future price known at signal time.
