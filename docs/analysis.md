# Analysis foundation (unreleased)

The deterministic close-price engine reads SQLite observations known at an explicit decision time. Fixed UTC buckets use the latest observed price in each completed interval. Only the most recent contiguous run is analyzed: gaps are not forward-filled. This is a conservative crypto-first policy; exchange calendars and market closures must be addressed before using it for equities.

RSI(14) uses Wilder smoothing, EMA(20/50/200) uses SMA initialization, MACD(12,26,9), Bollinger(20,2 population standard deviations), four-bar momentum and maximum drawdown are supported. Indicator periods are bars, not days. At 15 minutes RSI needs 15 closes and EMA200 needs 200 closes. Missing history returns None. Values are not investment recommendations. ATR, volume indicators and genuine OHLC candles require separate source data.

The engine is not wired into HA yet. No Market Score or trading signals are generated. Existing database schema and frontend remain unchanged; history_as_of adds a read-only query.
