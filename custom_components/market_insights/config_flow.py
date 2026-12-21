"""Configure CoinGecko Demo access."""
import voluptuous as vol
import homeassistant.helpers.config_validation as cv
from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from .const import DOMAIN, COINS, CONF_INTERVAL, DEFAULT_INTERVAL, CONF_COINS, CONF_TWELVE_KEY, CONF_TWELVE_SYMBOLS, TWELVE_SYMBOLS
from .providers.async_client import AsyncCoinGeckoClient, AuthenticationError
from .providers.client import ProviderError
from .providers.yahoo_parser import INDICES
from .providers.commodities import COMMODITIES
from .market_registry import INTERNATIONAL_LISTINGS,configured_international
from .swedish_watchlist import local_rows

def key_schema():
    return vol.Schema({vol.Required(CONF_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))})

class MarketConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _validate(self, user_input):
        try:
            client = AsyncCoinGeckoClient(async_get_clientsession(self.hass), user_input[CONF_API_KEY])
            await client.fetch(list(COINS))
        except AuthenticationError:
            return {"base": "invalid_auth"}
        except (ProviderError, ValueError):
            return {"base": "cannot_connect"}
        return {}

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            errors = await self._validate(user_input)
            if not errors:
                return self.async_create_entry(title="MarketInsights", data={CONF_API_KEY: user_input[CONF_API_KEY].strip()})
        return self.async_show_form(step_id="user", data_schema=key_schema(), errors=errors)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        errors = {}
        if user_input is not None:
            errors = await self._validate(user_input)
            if not errors:
                return self.async_update_reload_and_abort(self._get_reauth_entry(), data_updates={CONF_API_KEY: user_input[CONF_API_KEY].strip()})
        return self.async_show_form(step_id="reauth_confirm", data_schema=key_schema(), errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        errors = {}
        if user_input is not None:
            errors = await self._validate(user_input)
            if not errors:
                return self.async_update_reload_and_abort(self._get_reconfigure_entry(), data_updates={CONF_API_KEY: user_input[CONF_API_KEY].strip()})
        return self.async_show_form(step_id="reconfigure", data_schema=key_schema(), errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return MarketOptionsFlow()

class MarketOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors={}
        if user_input is not None:
            from .stock_watchlist import within_budget
            options={**self.config_entry.options, **user_input}
            try:
                configured_international(options)
            except (ValueError,TypeError):
                errors["base"]="international_limit"
            if not errors and within_budget(options):
                return self.async_create_entry(title="", data=options)
            if not errors:
                errors["base"]="stock_budget"
        international_choices={s:l.name+" ("+s+" / "+l.currency+")" for s,l in INTERNATIONAL_LISTINGS.items()}
        for l in configured_international(self.config_entry.options):
            international_choices.setdefault(l.provider_symbol,l.name+" ("+l.provider_symbol+" / "+l.currency+")")
        for row in local_rows(self.hass):
            international_choices[row["id"]]=row["name"]+" ("+row["id"]+" / SEK)"
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            vol.Required("equity_mode",default=self.config_entry.options.get("equity_mode","twelve_data")): vol.In({"twelve_data":"Twelve Data (30m)","hybrid":"Hybrid (Twelve Data 30m + Easy Stock 1D)"}),
            vol.Required("stock_discovery_enabled",default=self.config_entry.options.get("stock_discovery_enabled",False)): bool,
            vol.Required("discovery_enabled",default=self.config_entry.options.get("discovery_enabled",True)): bool,
            vol.Required('index_source',default=self.config_entry.options.get('index_source','yahoo' if self.config_entry.options.get('index_enabled') else 'disabled')): vol.In({'disabled':'Disabled','easy_stock':'Easy Stock (HA entities)','yahoo':'Yahoo (experimental direct)'}),
            vol.Required('index_symbols',default=self.config_entry.options.get('index_symbols',list(INDICES))): cv.multi_select({s:r[0] for s,r in INDICES.items()}),
            vol.Required("international_enabled",default=self.config_entry.options.get("international_enabled",False)): bool,
            vol.Required("international_symbols",default=self.config_entry.options.get("international_symbols",[])): cv.multi_select(international_choices),
            vol.Required("commodities_enabled",default=self.config_entry.options.get("commodities_enabled",False)): bool,
            vol.Required("commodity_symbols",default=self.config_entry.options.get("commodity_symbols",list(COMMODITIES))): cv.multi_select({s:r[0]+" ("+r[1]+")" for s,r in COMMODITIES.items()}),
            vol.Required(CONF_INTERVAL, default=self.config_entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)): vol.All(vol.Coerce(int), vol.Range(min=10, max=120)),
            vol.Required(CONF_COINS, default=self.config_entry.options.get(CONF_COINS, list(COINS))): vol.All(cv.multi_select(COINS), vol.Length(min=1)),
            vol.Optional(CONF_TWELVE_KEY, description={"suggested_value": self.config_entry.options.get(CONF_TWELVE_KEY, "")}): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            vol.Required(CONF_TWELVE_SYMBOLS, default=self.config_entry.options.get(CONF_TWELVE_SYMBOLS, list(TWELVE_SYMBOLS))): cv.multi_select({s:s for s in TWELVE_SYMBOLS})
        }),errors=errors)
