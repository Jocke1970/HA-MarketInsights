"""Authenticated, bounded history interface for the Lovelace card."""
from datetime import datetime, timezone, timedelta
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN
from .history import HistoryRequest
from .providers.client import ProviderError
from .providers.history import validate_demo

class MarketHistoryView(HomeAssistantView):
    url = "/api/market_insights/history"
    name = "api:market_insights:history"
    requires_auth = True

    async def get(self, request):
        hass = request.app["hass"]
        entries = [e for e in hass.config_entries.async_entries(DOMAIN)
                   if e.state.value == "loaded" and getattr(e, "runtime_data", None)]
        if len(entries) != 1:
            return self.json({"error":"MarketInsights not loaded"}, status_code=503)
        coordinator = entries[0].runtime_data
        try:
            coin = request.query["coin"]
            if coin not in coordinator.all_coins:
                raise ValueError("Instrument not enabled")
            currency = request.query.get("currency", "SEK")
            start = datetime.fromisoformat(request.query["start"])
            end = datetime.fromisoformat(request.query["end"])
            if start.utcoffset() is None or end.utcoffset() is None:
                raise ValueError("Timezone required")
            start = start.astimezone(timezone.utc)
            end = end.astimezone(timezone.utc)
            now = datetime.now(timezone.utc)
            # Round to UTC minute for reuse across identical frontend requests.
            start = start.replace(second=0, microsecond=0)
            end = end.replace(second=0, microsecond=0)
            req = HistoryRequest("crypto:"+coin, currency, start, end,
                                 request.query.get("interval", "daily"))
            validate_demo(req, now)
            result = await coordinator.history_cache.get(req)
        except (KeyError, ValueError, OverflowError):
            return self.json({"error":"Invalid range, currency or instrument; Demo supports 365 days, hourly max 100 days"}, status_code=400)
        except ProviderError:
            return self.json({"error":"Historical provider unavailable or rate limited"}, status_code=503)
        return self.json({"source":result.source,"currency":currency,
                          "requested_interval":req.interval,
                          "fetched_at":result.fetched_at.isoformat(),
                          "points":[{"t":p.observed_at.isoformat(),"v":float(p.price)} for p in result.points]})
