# HA-MarketInsights

Home Assistant market monitoring and virtual portfolio research. No real orders or brokerage integration.

Development: dev → beta → main. Target stable: 2027.1.0. See [b18 roadmap and runtime handover](docs/b18-roadmap.md) and [b21 HA acceptance checklist](docs/b21-acceptance.md).

## Installation

Add this repository to HACS as a custom integration repository and select the desired beta release. Restart Home Assistant, then add MarketInsights via Settings → Devices & services. A CoinGecko Demo API key is required; optional Twelve Data access enables US equities and FX. Optional Easy Stock entities provide market indices and, in Hybrid mode, daily stock analytics without additional external polling by MarketInsights. Configure matching USD equities in Easy Stock to enable the daily supplement.

Use the bundled Lovelace resource `/market_insights/market-insights-card.js` (JavaScript module) and card type `custom:market-insights-card`.

## Features

- Crypto prices, watchlists, technical indicators and experimental simulation signals.
- Optional NASDAQ stock watchlist and FX, global index bar and source diagnostics.
- Cached historical charts, virtual Championship and recorded-data backtesting.
- Crypto Discovery: bounded top-100 market scanner with manual watchlist additions and directional score v2.
- Optional Stock Discovery: eight predefined NASDAQ candidates, post-close scanning, shared local Twelve Data request limits and persistent scan reservations and restart-safe completed/partial results.
- Hybrid equity analysis: separate 30-minute Twelve Data signals and daily Easy Stock indicators.
- Compact instrument tiles, Forex header chips and approved PNG card branding.
- Optional commodity futures from configured Easy Stock entities (eight symbols, native USD price units, no extra MarketInsights provider polling). See [setup](docs/commodities.md).
- Responsive Hybrid analysis, gap recovery diagnostics, latest observed session sparklines, compact Signals and Championship standings.
- Persistent incremental preseason, immutable interval evidence, period archives and committed equity curves; official 2027 rule candidate remains locked.
- Collection gap evidence, read-only market registry, opt-in international equities (SE/DE/JP), native-currency daily analysis, Auto/Manual/All Market Focus and experimental Stock Focus.
- b19 aligns the 15-minute crypto collector to UTC quarter +5 minutes with bounded live recovery; see [gap recovery](docs/gap-recovery.md). See [b18 HA acceptance checklist](docs/b18-acceptance.md) before upgrading or enabling additional listings.
- b21: persistent chart history independent of Recorder, reference trading/calendar time axes, completed Easy Stock daily cache, separate crypto USD history and causal historical SEK conversion for USD equities. Coverage is explicitly qualified; no synthetic points or extra history-provider requests. See [local history](docs/local-history.md) and [session charts](docs/session-charts.md).
- Responsive market groups, consistent provider-evidence session indicators and clearer Crypto/Stocks watchlist search; see [history and UI](docs/history-ui.md).
- b22: filled BUY/SELL signal badges and full-width detail charts directly below the selected market group.
- Data stored under `/config/market_insights/`. Removing watches does not delete stored price history. For beta upgrades, back up data, restart HA and hard-refresh the browser; validate the endpoints and layout before stable promotion.

Beta software: HA runtime behavior, provider entitlements and browser layout require validation. See [release notes](docs/releases.md). Never share API keys.
