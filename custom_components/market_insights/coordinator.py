"""Periodic read-only collection."""
import logging
import sqlite3
from datetime import timedelta
from homeassistant.const import CONF_API_KEY
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import DOMAIN, COINS, CONF_INTERVAL, DEFAULT_INTERVAL, CONF_COINS, CONF_TWELVE_KEY, CONF_TWELVE_SYMBOLS, TWELVE_SYMBOLS
from .providers.async_client import AsyncCoinGeckoClient, AuthenticationError
from .providers.client import ProviderError
from .storage import QuoteStore
from .providers.twelve import TwelveClient
from .providers.budget import shared_budget
from datetime import datetime, timezone

_LOGGER = logging.getLogger(__name__)

class MarketCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.client = AsyncCoinGeckoClient(async_get_clientsession(hass), entry.data[CONF_API_KEY])
        from .history_cache import HistoryCache
        self.history_cache = HistoryCache(self.client)
        self.store = None
        from .icon_cache import IconCache
        self.icons = IconCache(hass.config.path(DOMAIN),self.client)
        self.icon_task = None
        from .discovery import DiscoveryCache
        self.discovery = DiscoveryCache(self.client)
        self.discovery_task = None
        self.stock_discovery=None
        self.stock_discovery_task=None
        if entry.options.get("stock_discovery_enabled",False) and entry.options.get(CONF_TWELVE_KEY,"").strip():
            from .stock_discovery import StockDiscovery
            adapter=None
            if entry.options.get("equity_mode","twelve_data")=="hybrid":
                from .easy_stock_equity_adapter import EasyStockEquityAdapter
                adapter=EasyStockEquityAdapter(hass)
            self.stock_discovery=StockDiscovery(TwelveClient(async_get_clientsession(hass),entry.options[CONF_TWELVE_KEY],shared_budget(hass)),adapter)
        self.entry = entry
        self.coins = entry.options.get(CONF_COINS, list(COINS))
        from .watchlist import normalize
        self.watchlist = normalize(entry.options.get("watchlist", []), self.coins)
        self.all_coins = list(dict.fromkeys([*self.coins, *self.watchlist]))
        self.usd_quotes = {}
        self.last_received = None
        self.inserted = 0
        self.preseason = {"status":"waiting"}
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(minutes=entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)))

    async def async_initialize(self):
        self.store = await self.hass.async_add_executor_job(QuoteStore, self.hass.config.path(DOMAIN))
        if self.stock_discovery:
            from homeassistant.helpers.storage import Store
            self.stock_discovery.persistence=Store(self.hass,1,"market_insights.stock_discovery")
            await self.stock_discovery.restore()

    async def _async_update_data(self):
        try:
            from .collection_recovery import collect_live
            quotes = await collect_live(self.client,self.all_coins)
            primary = [q for q in quotes if q.currency == "SEK"]
            self.usd_quotes = {q.instrument_id: q for q in quotes if q.currency == "USD"}
            self.inserted = await self.hass.async_add_executor_job(self.store.append, primary)
            self.last_received = datetime.now(timezone.utc)
            from .preseason import calculate
            try:
                self.preseason = await self.hass.async_add_executor_job(calculate, self.store, self.coins, self.last_received, tuple(self.watchlist))
            except Exception:
                _LOGGER.exception("Preseason replay failed; quote collection remains available")
                self.preseason = {"status":"error"}
            if self.icon_task is None or self.icon_task.done():
                self.icon_task = self.entry.async_create_background_task(self.hass,self.icons.ensure(self.hass,self.all_coins),"market_insights_icon_cache")
            if self.entry.options.get("discovery_enabled",True) and (self.discovery_task is None or self.discovery_task.done()):
                self.discovery_task=self.entry.async_create_background_task(self.hass,self.discovery.refresh(),"market_insights_discovery")
            if self.stock_discovery and (self.stock_discovery_task is None or self.stock_discovery_task.done()):
                from .stock_watchlist import configured_symbols
                self.stock_discovery_task=self.entry.async_create_background_task(self.hass,self.stock_discovery.refresh(configured_symbols(self.entry.options)),"market_insights_stock_discovery")
            return {q.instrument_id: q for q in primary}
        except AuthenticationError as exc:
            raise ConfigEntryAuthFailed(str(exc)) from None
        except (ProviderError, OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            raise UpdateFailed(str(exc)) from None

class TwelveCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, store):
        self.client = TwelveClient(async_get_clientsession(hass), entry.options[CONF_TWELVE_KEY],shared_budget(hass))
        from .stock_watchlist import active_symbols,normalize_stocks
        self.stock_watchlist=normalize_stocks(entry.options.get("stock_watchlist",[]))
        self.symbols=active_symbols(entry.options)
        self.store = store
        self.analysis = {}
        self.daily_analysis = {}
        self.equity_mode = entry.options.get("equity_mode","twelve_data")
        self.daily_adapter = None
        if self.equity_mode == "hybrid":
            from .easy_stock_equity_adapter import EasyStockEquityAdapter
            self.daily_adapter = EasyStockEquityAdapter(hass)
        super().__init__(hass, _LOGGER, name="market_insights_twelve", config_entry=entry,
                         update_interval=timedelta(minutes=30))

    async def _async_update_data(self):
        self.daily_analysis = {}
        if self.daily_adapter is not None:
            from .analysis.hybrid import daily_supplement
            now = datetime.now(timezone.utc)
            for symbol in self.symbols:
                if "/" not in symbol:
                    try:
                        self.daily_analysis[symbol] = daily_supplement(symbol,self.daily_adapter,now)
                    except Exception:
                        _LOGGER.exception("Daily supplement failed for %s",symbol)
                        self.daily_analysis[symbol] = {"status":"source_unavailable","source":"easy_stock","timeframe":"1d","currency":"USD"}
        try:
            quotes = await self.client.fetch(self.symbols,watch_stocks=self.stock_watchlist)
            await self.hass.async_add_executor_job(self.store.append, quotes)
            from .analysis.equity import assess_equity
            now = datetime.now(timezone.utc)
            def analyze_stocks():
                results = {}
                for q in quotes:
                    if q.instrument_id.startswith("equity:"):
                        symbol=q.instrument_id.rsplit(":",1)[1]
                        history=self.store.history_as_of(q.instrument_id,q.currency,q.source,now-timedelta(days=60),now)
                        results[q.instrument_id]=assess_equity(history,now,self.client.market_open.get(symbol))
                return results
            try:
                self.analysis = await self.hass.async_add_executor_job(analyze_stocks)
            except Exception:
                self.analysis = {}
                _LOGGER.exception("Equity analysis failed; quote collection remains available")
            return {q.instrument_id:q for q in quotes}
        except (ProviderError, OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            raise UpdateFailed(str(exc)) from None
