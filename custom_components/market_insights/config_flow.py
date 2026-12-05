"""Configure CoinGecko Demo access."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY
from .const import DOMAIN, CONF_INTERVAL, DEFAULT_INTERVAL
from .providers.client import CoinGeckoClient, ProviderError

class MarketConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            try:
                client = CoinGeckoClient(user_input[CONF_API_KEY])
                await self.hass.async_add_executor_job(client.fetch, ["bitcoin"])
            except (ProviderError, ValueError):
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="MarketInsights", data=user_input)
        return self.async_show_form(step_id="user", data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}), errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return MarketOptionsFlow()

class MarketOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            vol.Required(CONF_INTERVAL, default=self.config_entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)): vol.All(vol.Coerce(int), vol.Range(min=10, max=120))
        }))
