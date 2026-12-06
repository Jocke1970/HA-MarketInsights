"""Discover Easy Stock entities through HA's registry; no Yahoo requests."""
import logging
from datetime import datetime,timezone,timedelta
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from .providers.easy_stock import normalize
from .providers.yahoo_parser import INDICES
from .index_store import IndexStore

class EasyStockCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,quote_store):
        super().__init__(hass,logging.getLogger(__name__),name="market_insights_easy_stock",config_entry=entry,update_interval=timedelta(minutes=15))
        self.symbols=[s for s in entry.options.get("index_symbols",list(INDICES)) if s in INDICES]
        self.directory=quote_store.path.parent
        self.store=None
        self.diagnostics={}
    async def _async_update_data(self):
        if self.store is None:
            self.store=await self.hass.async_add_executor_job(IndexStore,self.directory)
        registry=er.async_get(self.hass)
        candidates={}
        for item in registry.entities.values():
            if item.platform!="easy_stock" or item.domain!="sensor" or item.disabled_by is not None:
                continue
            state=self.hass.states.get(item.entity_id)
            if state is not None and state.attributes.get("symbol") in self.symbols:
                candidates.setdefault(state.attributes["symbol"],[]).append(state)
        result={}
        self.diagnostics={}
        for symbol in self.symbols:
            states=candidates.get(symbol,[])
            if len(states)!=1:
                self.diagnostics[symbol]="Missing source" if not states else "Ambiguous source"
                continue
            state=states[0]
            try:
                result[symbol]=normalize(symbol,state.state,state.attributes,state.entity_id,state.last_updated,datetime.now(timezone.utc))
                self.diagnostics[symbol]="ok"
            except (ValueError,TypeError,ArithmeticError):
                self.diagnostics[symbol]="Invalid or unavailable source"
        await self.hass.async_add_executor_job(self.store.append_external,list(result.values()))
        return result
