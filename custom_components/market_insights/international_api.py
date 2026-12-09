"""Authenticated cache-only daily history for opted-in international listings."""
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN

class InternationalHistoryView(HomeAssistantView):
    url="/api/market_insights/international_history"
    name="api:market_insights:international_history"
    requires_auth=True
    async def get(self,request):
        hass=request.app["hass"]
        entries=[e for e in hass.config_entries.async_entries(DOMAIN) if e.state.value=="loaded" and getattr(e,"runtime_data",None)]
        if len(entries)!=1:
            return self.json({"error":"Integration not loaded"},status_code=503)
        c=getattr(entries[0].runtime_data,"international",None)
        symbol=request.query.get("symbol")
        if c is None or symbol not in {l.provider_symbol for l in c.listings}:
            return self.json({"error":"Instrument not enabled"},status_code=400)
        history=(c.data or {}).get(symbol,{}).get("history") if c.last_update_success else None
        if not history:
            return self.json({"error":"Local daily history unavailable"},status_code=503)
        return self.json({"symbol":symbol,"currency":history["currency"],"source":"easy_stock","timeframe":"1d",
                          "history":[[r["date"],r["close"]] for r in history["points"]]})
