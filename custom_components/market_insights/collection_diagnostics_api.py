"""Authenticated, local-only collection diagnostics."""
from datetime import datetime,timedelta,timezone
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN
from .collection_diagnostics import gap_window

class CollectionDiagnosticsView(HomeAssistantView):
    url="/api/market_insights/collection_diagnostics"
    name="api:market_insights:collection_diagnostics"
    requires_auth=True

    async def get(self,request):
        hass=request.app["hass"]
        entries=[e for e in hass.config_entries.async_entries(DOMAIN)
                 if e.state.value=="loaded" and getattr(e,"runtime_data",None)]
        if len(entries)!=1:
            return self.json({"error":"Integration not loaded"},status_code=503)
        c=entries[0].runtime_data
        now=datetime.now(timezone.utc)
        def read():
            events=c.collection_diagnostics.events(now-timedelta(hours=48),now) if c.collection_diagnostics else []
            return {"status":c.collection_diagnostics_status,"as_of":now.isoformat(),
                    "runtime":c.collection_runtime,"events":events,
                    "gaps":gap_window(c.store,list(c.all_coins),now)}
        try:
            return self.json(await hass.async_add_executor_job(read))
        except Exception:
            return self.json({"error":"Local diagnostics unavailable"},status_code=503)
