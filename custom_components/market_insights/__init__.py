"""MarketInsights Home Assistant integration."""

async def async_setup(hass, config):
    from .frontend import async_register_frontend
    await async_register_frontend(hass)
    return True

async def async_setup_entry(hass, entry):
    from .coordinator import MarketCoordinator

    coordinator = MarketCoordinator(hass, entry)
    await coordinator.async_initialize()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    coordinator.start_collection_schedule()
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True

async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, ["sensor"])
