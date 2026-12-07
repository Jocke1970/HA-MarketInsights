"""Authenticated cache-only discovery endpoint."""
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN

class DiscoveryView(HomeAssistantView):
    url="/api/market_insights/discovery"
    name="api:market_insights:discovery"
    requires_auth=True
    async def get(self,request):
        hass=request.app["hass"]
        entries=[e for e in hass.config_entries.async_entries(DOMAIN) if e.state.value=="loaded" and getattr(e,"runtime_data",None)]
        if len(entries)!=1:
            return self.json({"error":"Integration not loaded"},status_code=503)
        entry=entries[0]
        if request.query.get("type")=="stock":
            scanner=entry.runtime_data.stock_discovery
            if scanner is None:
                return self.json({"status":"disabled","candidates":[]})
            from .stock_watchlist import configured_symbols
            return self.json(scanner.snapshot(configured_symbols(entry.options)))
        if not entry.options.get("discovery_enabled",True):
            return self.json({"status":"disabled","candidates":[]})
        c=entry.runtime_data
        return self.json(c.discovery.snapshot(c.all_coins))
