# MarketInsights Premium card

Bundled at custom_components/market_insights/www/market-insights-card.js. The integration serves it at /market_insights/market-insights-card.js after HA restart.

Add a dashboard resource (JavaScript module):
/market_insights/market-insights-card.js

Add a manual card:
```yaml
type: custom:market-insights-card
```

By default, the card discovers MarketInsights price sensors by entity ID. Optional entities list and diagnostic_entity override are supported. History comes from authenticated HA Recorder history API, not direct SQLite access. Recorder must include the selected sensor. Period changes use real observations, with no synthetic data or technical scores. The selected asset, expanded sections and period persist during the card instance lifetime. UI runtime, static resource routing and history API require live HA validation.

For a full-width desktop layout, use a dedicated Panel view or a full-width section/card in a Sections dashboard. The card cannot override its parent dashboard width. Overview trends use available Recorder history in the selected period, not an assumed full period; unavailable trends display a dash.

## b20
Overview, Crypto and Stocks retain the Technical Analysis expander. Championship is available exclusively in its own tab; no duplicate expander. Market tiles are capped at 250px, with responsive grouping; the selected detail chart is not capped. Market and Stock Focus controls share a compact toolbar and expandable information. Sparkline colour represents the visible first-to-last change, independently of previous-close percentages.
