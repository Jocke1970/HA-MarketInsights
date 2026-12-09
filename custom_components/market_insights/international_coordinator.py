"""Read configured Easy Stock entities and existing local daily cache only."""
import logging
from datetime import datetime,timezone,timedelta
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from .providers.international_equity import build_record

class InternationalCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,listings):
        super().__init__(hass,logging.getLogger(__name__),name="market_insights_international",config_entry=entry,
                         update_interval=timedelta(minutes=15))
        self.listings=tuple(listings)

    async def _async_update_data(self):
        symbols={l.provider_symbol for l in self.listings}
        states={s:[] for s in symbols}
        caches={s:[] for s in symbols}
        for item in er.async_get(self.hass).entities.values():
            if item.platform!="easy_stock" or item.domain!="sensor" or item.disabled_by is not None:
                continue
            state=self.hass.states.get(item.entity_id)
            if state is not None and state.attributes.get("symbol") in symbols:
                states[state.attributes["symbol"]].append((state.state,dict(state.attributes),state.entity_id,state.last_updated))
        data=self.hass.data.get("easy_stock",{})
        if isinstance(data,dict):
            for c in data.values():
                symbol=getattr(c,"symbol",None)
                if symbol not in symbols:
                    continue
                payload=getattr(c,"data",None)
                rows=getattr(c,"_history",None)
                valid=getattr(c,"last_update_success",False) and isinstance(payload,dict)
                caches[symbol].append((symbol,payload.get("currency") if valid else None,
                                       list(rows) if valid and isinstance(rows,list) else None))
        now=datetime.now(timezone.utc)
        def collect():
            return {l.provider_symbol:build_record(l,states[l.provider_symbol],caches[l.provider_symbol],now) for l in self.listings}
        return await self.hass.async_add_executor_job(collect)
