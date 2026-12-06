"""Opt-in index collector using experimental Yahoo chart endpoint."""
import asyncio
import logging
from datetime import datetime,timezone,timedelta
from urllib.parse import quote as urlquote
import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator,UpdateFailed
from .providers.yahoo_parser import INDICES,parse
from .index_store import IndexStore

class IndexCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,quote_store):
        super().__init__(hass,logging.getLogger(__name__),name="market_insights_indices",config_entry=entry,update_interval=timedelta(minutes=30))
        self.session=async_get_clientsession(hass)
        self.quote_store=quote_store
        self.store=None
        self.diagnostics={}
        self.symbols=[s for s in entry.options.get("index_symbols",list(INDICES)) if s in INDICES]
        self.inserted=0
    async def _async_update_data(self):
        if self.store is None:
            self.store=await self.hass.async_add_executor_job(IndexStore,self.quote_store.path.parent)
        result={}
        self.diagnostics={}
        for symbol in self.symbols:
            try:
                async with self.session.get("https://query1.finance.yahoo.com/v8/finance/chart/"+urlquote(symbol,safe=""),
                    params={"range":"5d","interval":"15m"},headers={"User-Agent":"Mozilla/5.0"},
                    timeout=aiohttp.ClientTimeout(total=15),allow_redirects=False) as response:
                    self.diagnostics[symbol]=f"HTTP {response.status}"
                    if response.status==429:
                        break
                    if response.status==200:
                        result[symbol]=parse(symbol,await response.json(),datetime.now(timezone.utc))
                        self.diagnostics[symbol]="ok"
            except (aiohttp.ClientError,asyncio.TimeoutError,ValueError,KeyError,TypeError,IndexError,ArithmeticError,OSError):
                self.diagnostics[symbol]="Invalid response or transport error"
            await asyncio.sleep(2)
        for symbol in self.symbols:
            self.diagnostics.setdefault(symbol,"Not attempted")
        if not result:
            raise UpdateFailed("No valid index data; check provider access")
        await self.hass.async_add_executor_job(self.quote_store.append,[q for q,m in result.values()])
        self.inserted=await self.hass.async_add_executor_job(self.store.append,result)
        return result
