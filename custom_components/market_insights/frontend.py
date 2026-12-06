"""Serve the bundled Lovelace card from the integration directory."""
from pathlib import Path
from homeassistant.components.http import StaticPathConfig

CARD_URL = "/market_insights/market-insights-card.js"

async def async_register_frontend(hass):
    marker = "market_insights_frontend_registered"
    if hass.data.get(marker):
        return
    await hass.http.async_register_static_paths([
        StaticPathConfig(CARD_URL, str(Path(__file__).parent / "www" / "market-insights-card.js"), False)
    ])
    from .history_api import MarketHistoryView
    hass.http.register_view(MarketHistoryView())
    from .backtest_api import BacktestView
    hass.http.register_view(BacktestView())
    from .watchlist_api import WatchlistView
    hass.http.register_view(WatchlistView())
    hass.data[marker] = True
