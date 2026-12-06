# HA-MarketInsights

Home Assistant market monitoring and virtual portfolio research. No real orders or brokerage integration.

Development: dev → beta → main. Target stable: 2027.1.0.

## Installation

Add this repository to HACS as a custom integration repository and select the desired beta release. Restart Home Assistant, then add MarketInsights via Settings → Devices & services. A CoinGecko Demo API key is required; optional Twelve Data access enables US equities and FX. Optional Easy Stock entities provide market indices without additional external polling by MarketInsights.

Use the bundled Lovelace resource `/market_insights/market-insights-card.js` (JavaScript module) and card type `custom:market-insights-card`.

## Features

- Crypto prices, watchlists, technical indicators and experimental simulation signals.
- Optional NASDAQ stock watchlist and FX, global index bar and source diagnostics.
- Cached historical charts, virtual Championship and recorded-data backtesting.
- Crypto Discovery: bounded top-100 market scanner with manual watchlist additions.
- Data stored under `/config/market_insights/`. Removing watches does not delete stored price history.

Beta software: HA runtime behavior, provider entitlements and browser layout require validation. See [release notes](docs/releases.md). Never share API keys.
