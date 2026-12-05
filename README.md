# HA-MarketInsights

Home Assistant cryptocurrency and market monitoring for virtual portfolio research. No real orders or brokerage integration.

Development branch: dev. Target stable: 2027.1.0.

## Development installation

Copy custom_components/market_insights to your Home Assistant config/custom_components directory and restart HA. Add MarketInsights through Settings → Devices & services → Add integration. Enter a CoinGecko Demo API key. Five SEK price sensors are created; data is collected every 15 minutes by default and persisted in config/market_insights/market.sqlite3. Do not share the API key. Options allow a 10–120 minute interval. This is a development build, not a released HACS beta.

Stocks, analysis and virtual portfolios are not implemented yet.
