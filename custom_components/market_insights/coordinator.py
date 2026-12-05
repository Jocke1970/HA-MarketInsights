"""Periodic read-only collection."""
import logging
from datetime import timedelta
from homeassistant.const import CONF_API_KEY
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import DOMAIN, COINS, CONF_INTERVAL, DEFAULT_INTERVAL
from .providers.client import CoinGeckoClient, ProviderError
from .storage import QuoteStore

_LOGGER = logging.getLogger(__name__)

class MarketCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.client = CoinGeckoClient(entry.data[CONF_API_KEY])
        self.store = None
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(minutes=entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)))

    async def async_initialize(self):
        self.store = await self.hass.async_add_executor_job(QuoteStore, self.hass.config.path(DOMAIN))

    def _collect(self):
        quotes = self.client.fetch(list(COINS))
        self.store.append(quotes)
        return {q.instrument_id: q for q in quotes}

    async def _async_update_data(self):
        try:
            return await self.hass.async_add_executor_job(self._collect)
        except (ProviderError, OSError, ValueError, RuntimeError) as exc:
            raise UpdateFailed(str(exc)) from None
