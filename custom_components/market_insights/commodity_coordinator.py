"""Read configured Easy Stock sensors without provider requests or ledger writes."""
import logging
from datetime import datetime,timezone,timedelta
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from .providers.commodities import COMMODITIES,normalize

class CommodityCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,logging.getLogger(__name__),name="market_insights_commodities",config_entry=entry,update_interval=timedelta(minutes=15))
        self.symbols=list(dict.fromkeys(s for s in entry.options.get("commodity_symbols",list(COMMODITIES)) if s in COMMODITIES))
        self.diagnostics={}
    async def _async_update_data(self):
        candidates={}
        for item in er.async_get(self.hass).entities.values():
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
                self.diagnostics[symbol]="missing_source" if not states else "ambiguous_source"
                continue
            state=states[0]
            try:
                result[symbol]=normalize(symbol,state.state,state.attributes,state.entity_id,state.last_updated,datetime.now(timezone.utc))
                self.diagnostics[symbol]="ok"
            except (ValueError,TypeError,ArithmeticError):
                self.diagnostics[symbol]="invalid_or_unavailable_source"
        return result
