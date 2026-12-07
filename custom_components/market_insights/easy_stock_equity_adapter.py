"""Optional HA bridge for explicitly requested USD equity symbols.

Reads registry and Easy Stock v0.6.0 in-memory cache, never calls Yahoo.
The private _history interface is isolated here; incompatible versions
fail closed. No polling, sensors, storage writes or source switching.
"""
from datetime import datetime,timezone
from homeassistant.helpers import entity_registry as er
from .providers.easy_stock_equity import normalize_equity,completed_daily_history,select_source
from .stock_watchlist import valid_symbol

class EasyStockEquityAdapter:
    def __init__(self,hass):
        self.hass=hass

    def snapshot(self,symbol,now=None):
        if not valid_symbol(symbol):
            raise ValueError("Invalid symbol")
        now=now or datetime.now(timezone.utc)
        registry=er.async_get(self.hass)
        states=[]
        for item in registry.entities.values():
            if item.platform!="easy_stock" or item.domain!="sensor" or item.disabled_by is not None:
                continue
            state=self.hass.states.get(item.entity_id)
            if state is not None and state.attributes.get("symbol")==symbol:
                states.append({"symbol":symbol,"state":state})
        state=select_source(symbol,states)["state"]
        quote=normalize_equity(symbol,state.state,state.attributes,state.entity_id,state.last_updated,now)
        data=self.hass.data.get("easy_stock",{})
        if not isinstance(data,dict):
            raise ValueError("Incompatible Easy Stock cache")
        matches=[c for c in data.values() if getattr(c,"symbol",None)==symbol]
        if len(matches)!=1 or not getattr(matches[0],"last_update_success",False):
            raise ValueError("Missing, ambiguous or unavailable history source")
        coordinator=matches[0]
        if not isinstance(getattr(coordinator,"data",None),dict) or coordinator.data.get("currency")!="USD":
            raise ValueError("Unexpected history currency")
        history=completed_daily_history(symbol,{"symbol":symbol,"history":getattr(coordinator,"_history",None)},now)
        return {"quote":quote,"history":history}
