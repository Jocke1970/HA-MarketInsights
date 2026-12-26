"""Serve the bundled Lovelace card from the integration directory."""
from pathlib import Path
from homeassistant.components.http import StaticPathConfig

CARD_URL = "/market_insights/market-insights-card.js"

async def async_register_frontend(hass):
    marker = "market_insights_frontend_registered"
    if hass.data.get(marker):
        return
    from .const import DOMAIN
    directory = Path(hass.config.path(DOMAIN)) / 'icons'
    await hass.async_add_executor_job(lambda: directory.mkdir(parents=True,exist_ok=True))
    await hass.http.async_register_static_paths([
        StaticPathConfig(CARD_URL, str(Path(__file__).parent / "www" / "market-insights-card.js"), False),
        StaticPathConfig("/market_insights/icons", str(directory), False),
        StaticPathConfig("/market_insights/brand.png", str(Path(__file__).parent / "brand" / "icon.png"), True),
        StaticPathConfig("/market_insights/brand.svg", str(Path(__file__).parent / "brand" / "icon.svg"), True)
    ])
    from .history_api import MarketHistoryView
    hass.http.register_view(MarketHistoryView())
    from .local_history_api import LocalHistoryView
    hass.http.register_view(LocalHistoryView())
    from .daily_chart_api import DailyChartView
    hass.http.register_view(DailyChartView())
    from .backtest_api import BacktestView
    hass.http.register_view(BacktestView())
    from .watchlist_api import WatchlistView
    hass.http.register_view(WatchlistView())
    from .discovery_api import DiscoveryView
    hass.http.register_view(DiscoveryView())
    from .collection_diagnostics_api import CollectionDiagnosticsView
    hass.http.register_view(CollectionDiagnosticsView())
    from .myportfolio_sources_api import MyPortfolioSourcesView
    hass.http.register_view(MyPortfolioSourcesView())
    from .myportfolio_candidates_api import MyPortfolioCandidatesView
    hass.http.register_view(MyPortfolioCandidatesView())
    from .myportfolio_registry_api import MyPortfolioRegistryView
    hass.http.register_view(MyPortfolioRegistryView())
    from .market_registry_api import MarketRegistryView
    hass.http.register_view(MarketRegistryView())
    from .international_api import InternationalHistoryView
    hass.http.register_view(InternationalHistoryView())
    from .championship_curve_api import ChampionshipCurveView
    hass.http.register_view(ChampionshipCurveView())
    from .championship_trades_api import ChampionshipTradesView
    hass.http.register_view(ChampionshipTradesView())
    hass.data[marker] = True
