"""Periodic read-only collection."""
import logging
import sqlite3
from datetime import timedelta
from homeassistant.const import CONF_API_KEY
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import DOMAIN, COINS, CONF_INTERVAL, DEFAULT_INTERVAL
from .providers.async_client import AsyncCoinGeckoClient, AuthenticationError
from .providers.client import ProviderError
from .storage import QuoteStore

_LOGGER = logging.getLogger(__name__)

class MarketCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.client = AsyncCoinGeckoClient(async_get_clientsession(hass), entry.data[CONF_API_KEY])
        self.store = None
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(minutes=entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)))

    async def async_initialize(self):
        self.store = await self.hass.async_add_executor_job(QuoteStore, self.hass.config.path(DOMAIN))

    async def _async_update_data(self):
        try:
            quotes = await self.client.fetch(list(COINS))
            await self.hass.async_add_executor_job(self.store.append, quotes)
            return {q.instrument_id: q for q in quotes}
        except AuthenticationError as exc:
            raise ConfigEntryAuthFailed(str(exc)) from None
        except (ProviderError, OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            raise UpdateFailed(str(exc)) from None
