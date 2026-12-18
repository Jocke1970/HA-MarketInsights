"""Authenticated native-currency chart history; no provider requests."""
from datetime import datetime, timezone
import sqlite3

from homeassistant.components.http import HomeAssistantView

from .const import DOMAIN
from .local_history import PERIODS, enabled_series, read_local_history


class LocalHistoryView(HomeAssistantView):
    url = "/api/market_insights/local_history"
    name = "api:market_insights:local_history"
    requires_auth = True

    async def get(self, request):
        hass = request.app["hass"]
        entries = [e for e in hass.config_entries.async_entries(DOMAIN)
                   if e.state.value == "loaded" and getattr(e, "runtime_data", None)]
        if len(entries) != 1 or entries[0].runtime_data.store is None:
            return self.json({"error": "Integration not loaded"}, status_code=503)
        entry = entries[0]
        coordinator = entry.runtime_data
        try:
            instrument = request.query["instrument_id"]
            currency = request.query["currency"]
            hours = int(request.query["hours"])
            source = enabled_series(coordinator.all_coins, entry.options).get((instrument, currency))
            if hours not in PERIODS or source is None:
                raise ValueError("Unsupported history request")
        except (KeyError, ValueError, TypeError, OverflowError):
            return self.json({"error": "Invalid range, instrument or currency"}, status_code=400)
        path = coordinator.store.path
        if instrument.startswith("crypto:") and currency == "USD":
            cache = getattr(coordinator, "chart_currency", None)
            if cache is None:
                return self.json({"error": "Chart currency history unavailable"}, status_code=503)
            path = cache.path
        cadence = getattr(coordinator, "collection_interval", None)
        interval = cadence.total_seconds() / 60 if cadence is not None else None
        try:
            result = await hass.async_add_executor_job(
                read_local_history, path, instrument, currency,
                source, hours, datetime.now(timezone.utc), interval,
            )
        except (ValueError, TypeError, ArithmeticError, OSError, sqlite3.Error):
            return self.json({"error": "Local quote history unavailable"}, status_code=503)
        return self.json(result)
