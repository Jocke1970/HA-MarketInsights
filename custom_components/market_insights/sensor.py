"""CoinGecko price sensors."""
from datetime import datetime, timezone, timedelta
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import COINS, DOMAIN

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([MarketPriceSensor(entry.runtime_data, entry.entry_id, coin, symbol) for coin, symbol in COINS.items()])

class MarketPriceSensor(CoordinatorEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "SEK"
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry_id, coin, symbol):
        super().__init__(coordinator)
        self.key = f"crypto:{coin}"
        self._attr_name = f"{symbol} price"
        self._attr_unique_id = f"{entry_id}_{coin}_sek"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry_id)}, "name": "MarketInsights", "manufacturer": "MarketInsights"}

    @property
    def quote(self):
        return (self.coordinator.data or {}).get(self.key)

    @property
    def available(self):
        return super().available and self.quote is not None and self.quote.is_fresh(datetime.now(timezone.utc), self.coordinator.update_interval * 2)

    @property
    def native_value(self):
        return float(self.quote.price) if self.quote else None

    @property
    def extra_state_attributes(self):
        q = self.quote
        return {"source": q.source, "observed_at": q.observed_at.isoformat(), "received_at": q.received_at.isoformat()} if q else {}
