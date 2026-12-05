# MarketInsights Premium card

Bundled at custom_components/market_insights/www/market-insights-card.js. The integration serves it at /market_insights/market-insights-card.js after HA restart.

Add a dashboard resource (JavaScript module):
/market_insights/market-insights-card.js?v=2026.12.0b4

Add a manual card:
```yaml
type: custom:market-insights-card
```

By default, the card discovers MarketInsights price sensors by entity ID. Optional entities list and diagnostic_entity override are supported. History comes from authenticated HA Recorder history API, not direct SQLite access. Recorder must include the selected sensor. Period changes use real observations, with no synthetic data or technical scores. The selected asset, expanded sections and period persist during the card instance lifetime. UI runtime, static resource routing and history API require live HA validation.
