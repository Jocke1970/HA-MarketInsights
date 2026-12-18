"""Periodic read-only collection."""
import logging
import sqlite3
import asyncio
from uuid import uuid4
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
        self.collection_diagnostics = None
        self.collection_diagnostics_status = "unavailable"
        self.collection_runtime = uuid4().hex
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
        self.chart_currency = None
        self.last_received = None
        self.inserted = 0
        self.preseason = {"status":"waiting"}
        self.championship_state = None
        self.championship_candidate = None
        self.championship_manifest_error = False
        from .collection_recovery import shared_extra_budget
        self.collection_interval = timedelta(minutes=entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL))
        self.bucket_aligned = self.collection_interval == timedelta(minutes=15)
        self.extra_budget = shared_extra_budget(hass)
        self._collection_lock = asyncio.Lock()
        self._aligned_task = None
        self._last_complete_bucket = None
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=None if self.bucket_aligned else self.collection_interval)

    def start_collection_schedule(self):
        """One UTC wall-clock schedule, registered only after first refresh."""
        if not self.bucket_aligned:
            return
        from homeassistant.core import callback
        from homeassistant.helpers.event import async_track_utc_time_change
        from .collection_recovery import POLL_MINUTES, quarter_start

        @callback
        def scheduled(_now):
            if self._collection_lock.locked() or (self._aligned_task is not None and not self._aligned_task.done()):
                return
            if self._last_complete_bucket == quarter_start(datetime.now(timezone.utc)):
                return  # Startup/manual refresh already collected this quarter.
            self._aligned_task = self.entry.async_create_background_task(
                self.hass, self.async_refresh(), "market_insights_aligned_collection")

        self.entry.async_on_unload(async_track_utc_time_change(
            self.hass, scheduled, minute=list(POLL_MINUTES), second=0))

    async def async_initialize(self):
        self.store = await self.hass.async_add_executor_job(QuoteStore, self.hass.config.path(DOMAIN))
        try:
            from .chart_currency import ChartCurrencyStore
            self.chart_currency = await self.hass.async_add_executor_job(ChartCurrencyStore, self.hass.config.path(DOMAIN))
        except Exception:
            _LOGGER.warning("Chart currency storage unavailable; collection continues", exc_info=True)
        try:
            from .collection_diagnostics import CollectionDiagnostics
            self.collection_diagnostics = await self.hass.async_add_executor_job(
                CollectionDiagnostics,self.hass.config.path(DOMAIN))
            await self._record_collection("runtime_start",uuid4().hex,datetime.now(timezone.utc),
                                          {"coins":list(self.all_coins),"interval_seconds":self.collection_interval.total_seconds(),
                                           "schedule":"utc_quarter_plus_5" if self.bucket_aligned else "interval"})
        except Exception:
            _LOGGER.exception("Collection diagnostics unavailable; collection continues")
        try:
            from .championship_state import IncrementalChampionshipStore
            self.championship_state = await self.hass.async_add_executor_job(
                IncrementalChampionshipStore,self.hass.config.path(DOMAIN))
        except Exception:
            _LOGGER.exception("Persistent preseason storage unavailable; quotes remain available")
        try:
            from .championship_readiness import validate_candidate
            self.championship_candidate = await self.hass.async_add_executor_job(validate_candidate)
        except Exception:
            self.championship_manifest_error = True
            _LOGGER.exception("Championship 2027 rule candidate validation failed; official remains locked")
        if self.stock_discovery:
            from homeassistant.helpers.storage import Store
            self.stock_discovery.persistence=Store(self.hass,1,"market_insights.stock_discovery")
            await self.stock_discovery.restore()

    async def _record_collection(self,kind,poll_id,stamp,payload):
        if self.collection_diagnostics is None:
            return
        try:
            await self.hass.async_add_executor_job(self.collection_diagnostics.record,
                self.collection_runtime,poll_id,kind,stamp,payload)
            self.collection_diagnostics_status="ok"
        except Exception:
            self.collection_diagnostics_status="storage_error"
            _LOGGER.warning("Collection diagnostics write failed",exc_info=True)

    async def _async_update_data(self):
        async with self._collection_lock:
            return await self._collect()

    async def _collect(self):
        poll_id=uuid4().hex
        started=datetime.now(timezone.utc)
        retry_times=[]
        bucket_evidence={}
        stage="provider"
        outcome=None
        await self._record_collection("poll_start",poll_id,started,
                                      {"coins":list(self.all_coins)})
        try:
            from .collection_recovery import collect_live, collect_bucket, live_snapshot, quarter_start, missing_current_bucket
            on_retry=lambda:retry_times.append(datetime.now(timezone.utc).isoformat())
            if self.bucket_aligned:
                quotes = await collect_bucket(self.client,self.all_coins,self.extra_budget,
                                              evidence=bucket_evidence,on_retry=on_retry)
            else:
                quotes = await collect_live(self.client,self.all_coins,on_retry=on_retry)
            primary = [q for q in quotes if q.currency == "SEK"]
            live, usd = live_snapshot(quotes)
            stage="quote_storage"
            self.inserted,write_results = await self.hass.async_add_executor_job(self.store.append_with_outcomes, primary)
            self.usd_quotes = usd
            self.last_received = datetime.now(timezone.utc)
            bucket = quarter_start(self.last_received)
            if self.bucket_aligned and not missing_current_bucket(primary,self.all_coins,bucket):
                self._last_complete_bucket = bucket
            outcome={"status":"ok","inserted":self.inserted,
                     "quotes":write_results,
                     "missing_coins":sorted(set(self.all_coins)-{q.instrument_id.removeprefix("crypto:") for q in primary})}
            stage="post_collection"
            from .preseason import calculate
            try:
                if self.championship_state is None:
                    raise RuntimeError("Persistent preseason storage unavailable")
                self.preseason = await self.hass.async_add_executor_job(calculate, self.store, self.coins,
                    self.last_received, tuple(self.watchlist),self.championship_state)
            except Exception:
                _LOGGER.exception("Preseason replay failed; quote collection remains available")
                from functools import partial
                try:
                    self.preseason = await self.hass.async_add_executor_job(partial(calculate,self.store,
                        self.coins,self.last_received,tuple(self.watchlist),analysis_only=True))
                except Exception:
                    self.preseason = {"status":"error","official_enabled":False}
            from .championship_readiness import readiness
            self.preseason["official_readiness"]=readiness(
                self.last_received,self.coins,self.collection_interval.total_seconds()/60,
                self.preseason.get("analysis"),candidate=self.championship_candidate,
                manifest_error=self.championship_manifest_error,
                storage_ready=self.championship_state is not None and self.preseason.get("status") not in ("error","storage_error"))
            if self.icon_task is None or self.icon_task.done():
                self.icon_task = self.entry.async_create_background_task(self.hass,self.icons.ensure(self.hass,self.all_coins),"market_insights_icon_cache")
            if self.entry.options.get("discovery_enabled",True) and (self.discovery_task is None or self.discovery_task.done()):
                self.discovery_task=self.entry.async_create_background_task(self.hass,self.discovery.refresh(),"market_insights_discovery")
            if self.stock_discovery and (self.stock_discovery_task is None or self.stock_discovery_task.done()):
                from .stock_watchlist import configured_symbols
                self.stock_discovery_task=self.entry.async_create_background_task(self.hass,self.stock_discovery.refresh(configured_symbols(self.entry.options)),"market_insights_stock_discovery")
            if self.chart_currency is not None:
                try:
                    await self.hass.async_add_executor_job(self.chart_currency.append, quotes)
                except Exception:
                    _LOGGER.warning("Chart currency write failed; primary ledger unaffected", exc_info=True)
            return live
        except AuthenticationError as exc:
            outcome={"status":"failed","stage":stage,"reason":"authentication"}
            raise ConfigEntryAuthFailed(str(exc)) from None
        except (ProviderError, OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            from .collection_diagnostics import failure_reason
            outcome={"status":"failed","stage":stage,"reason":failure_reason(exc,stage),
                     "quotes":outcome.get("quotes",[]) if outcome else []}
            raise UpdateFailed(str(exc)) from None
        except asyncio.CancelledError:
            outcome={"status":"cancelled","stage":stage,
                     "quotes":outcome.get("quotes",[]) if outcome else []}
            raise
        finally:
            if outcome is None:
                outcome={"status":"failed","stage":stage,"reason":"unexpected"}
            outcome["retry_times"]=retry_times
            if bucket_evidence:
                outcome["bucket_recovery"]=bucket_evidence
            await self._record_collection("poll_end",poll_id,datetime.now(timezone.utc),outcome)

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
