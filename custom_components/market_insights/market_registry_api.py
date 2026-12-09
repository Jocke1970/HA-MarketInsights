"""Authenticated, read-only market registry; does not collect quotes."""
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN
from .market_registry import registry_snapshot

class MarketRegistryView(HomeAssistantView):
    url="/api/market_insights/market_registry"
    name="api:market_insights:market_registry"
    requires_auth=True

    async def get(self,request):
        hass=request.app["hass"]
        entries=[e for e in hass.config_entries.async_entries(DOMAIN)
                 if e.state.value=="loaded" and getattr(e,"runtime_data",None)]
        if len(entries)!=1:
            return self.json({"error":"Integration not loaded"},status_code=503)
        try:
            return self.json(registry_snapshot(entries[0].options))
        except (ValueError,TypeError,KeyError):
            return self.json({"error":"Invalid market configuration"},status_code=503)
