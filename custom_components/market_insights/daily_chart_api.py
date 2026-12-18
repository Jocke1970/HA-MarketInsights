"""Authenticated, allowlisted Easy Stock cache access. No provider requests."""
from datetime import datetime, timezone

from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .daily_chart import enabled_daily_series, project_daily


class DailyChartView(HomeAssistantView):
    url = "/api/market_insights/daily_chart"
    name = "api:market_insights:daily_chart"
    requires_auth = True

    async def get(self, request):
        hass = request.app["hass"]
        entries = [e for e in hass.config_entries.async_entries(DOMAIN)
                   if e.state.value == "loaded" and getattr(e, "runtime_data", None)]
        if len(entries) != 1:
            return self.json({"error": "Integration not loaded"}, status_code=503)
        try:
            instrument, currency = request.query["instrument_id"], request.query["currency"]
            hours = int(request.query["hours"])
            listing = enabled_daily_series(entries[0].options)[(instrument, currency)]
            if hours not in (720, 8760):
                raise ValueError("Invalid range")
        except (KeyError, ValueError, TypeError, OverflowError):
            return self.json({"error": "Daily series not enabled"}, status_code=400)
        try:
            symbol = listing.provider_symbol
            matches = []
            for item in er.async_get(hass).entities.values():
                if item.platform == "easy_stock" and item.domain == "sensor" and item.disabled_by is None:
                    state = hass.states.get(item.entity_id)
                    if state is not None and state.attributes.get("symbol") == symbol:
                        matches.append(state)
            if len(matches) != 1 or matches[0].attributes.get("currency") != listing.currency:
                raise ValueError("Missing or ambiguous source entity")
            data = hass.data.get("easy_stock")
            if not isinstance(data, dict):
                raise ValueError("Incompatible cache")
            sources = [c for c in data.values() if getattr(c, "symbol", None) == symbol]
            if len(sources) != 1 or not getattr(sources[0], "last_update_success", False):
                raise ValueError("Daily cache unavailable")
            source = sources[0]
            if not isinstance(getattr(source, "data", None), dict) or source.data.get("currency") != listing.currency:
                raise ValueError("Unexpected cache currency")
            # Bounded synchronous projection from already-cached memory, no network/IO.
            result = project_daily(listing, currency, getattr(source, "_history", None), hours, datetime.now(timezone.utc))
        except (ValueError, TypeError, AttributeError, ArithmeticError):
            return self.json({"error": "Validated daily cache unavailable"}, status_code=503)
        return self.json(result)
