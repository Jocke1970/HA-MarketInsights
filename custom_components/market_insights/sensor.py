"""CoinGecko price sensors."""
from datetime import datetime, timezone, timedelta
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import COINS, DOMAIN, CONF_TWELVE_KEY, CONF_TWELVE_SYMBOLS, TWELVE_SYMBOLS
from .providers.twelve_parser import instrument_id
from .stock_watchlist import active_symbols
from .market_registry import crypto_listing,twelve_listing,index_listing,commodity_listing,metadata

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    entities = [MarketPriceSensor(coordinator, entry.entry_id, coin, COINS[coin]) for coin in coordinator.coins]
    entities.extend(MarketPriceSensor(coordinator, entry.entry_id, coin, row["symbol"]+" ("+coin+")") for coin,row in coordinator.watchlist.items())
    entities.append(CollectionSensor(coordinator, entry.entry_id))
    entities.append(PreseasonSensor(coordinator, entry.entry_id))
    for coin in coordinator.coins:
        for metric in ('market_score','risk_score'):
            entities.append(ScoreSensor(coordinator, entry.entry_id, coin, metric))
    async_add_entities(entities)
    if entry.options.get('index_source', 'disabled') == 'easy_stock':
        from .easy_stock_coordinator import EasyStockCoordinator
        external=EasyStockCoordinator(hass,entry,coordinator.store)
        if external.symbols:
            async_add_entities([ExternalIndexSensor(external,entry.entry_id,s) for s in external.symbols],update_before_add=False)
            await external.async_refresh()
    elif entry.options.get('index_source', 'disabled') == 'yahoo':
        from .index_coordinator import IndexCoordinator
        indices=IndexCoordinator(hass,entry,coordinator.store)
        if indices.symbols:
            async_add_entities([IndexSensor(indices,entry.entry_id,s) for s in indices.symbols],update_before_add=False)
            await indices.async_refresh()
    if entry.options.get("commodities_enabled",False):
        from .commodity_coordinator import CommodityCoordinator
        commodities=CommodityCoordinator(hass,entry)
        if commodities.symbols:
            async_add_entities([CommoditySensor(commodities,entry.entry_id,s) for s in commodities.symbols],update_before_add=False)
            await commodities.async_refresh()
    from .market_registry import enabled_international
    from .international_coordinator import InternationalCoordinator
    listings=enabled_international(entry.options)
    if listings:
        international=InternationalCoordinator(hass,entry,listings)
        coordinator.international=international
        async_add_entities([InternationalEquitySensor(international,entry.entry_id,l) for l in listings],update_before_add=False)
        await international.async_refresh()
    from .stock_watchlist import active_symbols
    if entry.options.get(CONF_TWELVE_KEY, "").strip() and active_symbols(entry.options):
        from .coordinator import TwelveCoordinator
        extra = TwelveCoordinator(hass, entry, coordinator.store)
        async_add_entities([TwelveSensor(extra, entry.entry_id, symbol) for symbol in extra.symbols], update_before_add=False)
        await extra.async_refresh()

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
        return super().available and self.quote is not None and self.quote.is_fresh(datetime.now(timezone.utc), getattr(self.coordinator, 'collection_interval', self.coordinator.update_interval) * 2)

    @property
    def native_value(self):
        return float(self.quote.price) if self.quote else None

    @property
    def extra_state_attributes(self):
        q = self.quote
        attrs = {"interval_minutes": getattr(self.coordinator, 'collection_interval', self.coordinator.update_interval).total_seconds() / 60, "instrument_id": self.key}
        if self.key.startswith("crypto:"):
            coin = self.key.removeprefix("crypto:")
            watch = getattr(self.coordinator, "watchlist", {}).get(coin)
            attrs.update({"coin_id":coin,"watch_only":watch is not None,"symbol":watch["symbol"] if watch else COINS.get(coin,coin)})
            if watch:
                attrs["instrument_name"] = watch["name"]
            attrs.update(metadata(crypto_listing(coin,attrs["symbol"],attrs.get("instrument_name"))))
        if not q:
            return attrs
        attrs.update({"source": q.source, "observed_at": q.observed_at.isoformat(), "received_at": q.received_at.isoformat()})
        usd = getattr(self.coordinator, "usd_quotes", {}).get(self.key)
        if usd is not None and usd.observed_at == q.observed_at and usd.received_at == q.received_at:
            attrs["price_usd"] = float(usd.price)
        return attrs

class CollectionSensor(CoordinatorEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = True
    _attr_name = "Crypto last collection"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator)
        self._attr_unique_id = entry_id + "_crypto_collection"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry_id)}, "name":"MarketInsights"}

    @property
    def native_value(self):
        return self.coordinator.last_received

    @property
    def extra_state_attributes(self):
        return {"active_coins":self.coordinator.all_coins,"active_stocks":[s for s in active_symbols(self.coordinator.entry.options) if "/" not in s],"discovery_enabled":self.coordinator.entry.options.get("discovery_enabled",True),"inserted_rows":self.coordinator.inserted,"received_quotes":len(self.coordinator.data or {}),"interval_minutes":getattr(self.coordinator, 'collection_interval', self.coordinator.update_interval).total_seconds()/60}

class TwelveSensor(MarketPriceSensor):
    def __init__(self, coordinator, entry_id, symbol):
        super().__init__(coordinator, entry_id, symbol, symbol)
        self.key = instrument_id(symbol)
        self._attr_unique_id = entry_id + "_twelve_" + symbol
        self._attr_native_unit_of_measurement = TWELVE_SYMBOLS.get(symbol,"USD")

    @property
    def available(self):
        return self.coordinator.last_update_success and self.quote is not None

    @property
    def extra_state_attributes(self):
        attrs = super().extra_state_attributes
        symbol = self.key.removeprefix("equity:XNAS:") if self.key.startswith("equity:") else self.key.removeprefix("fx:").replace(":", "/")
        attrs["symbol"] = symbol
        watch=self.coordinator.stock_watchlist.get(symbol)
        attrs["watch_only"] = watch is not None
        if watch:
            attrs["instrument_name"]=watch["name"]
            attrs["mic_code"]=watch["mic_code"]
        attrs["provider_status"] = self.coordinator.client.diagnostics.get(symbol, "waiting")
        attrs["market_open"] = self.coordinator.client.market_open.get(symbol)
        attrs.update(metadata(twelve_listing(symbol,watch),market_open=attrs["market_open"],
                              source_ok=self.available and attrs["provider_status"]=="ok"))
        if self.key.startswith("equity:"):
            attrs["technical_analysis"] = self.coordinator.analysis.get(self.key)
            attrs["equity_mode"] = self.coordinator.equity_mode
            attrs["stock_attention"]=(attrs["technical_analysis"] or {}).get("attention")
            if self.coordinator.equity_mode == "hybrid":
                attrs["daily_analysis"] = self.coordinator.daily_analysis.get(symbol)
                daily_focus=(attrs["daily_analysis"] or {}).get("attention")
                if daily_focus and daily_focus.get("status")=="partial":
                    attrs["stock_attention"]=daily_focus
        fx = (self.coordinator.data or {}).get("fx:USD:SEK")
        q = self.quote
        if q and self.available and q.currency == "USD" and fx and abs(q.observed_at-fx.observed_at) <= timedelta(minutes=60):
            attrs["price_sek"] = float(q.price * fx.price)
            attrs["fx_rate"] = float(fx.price)
            attrs["fx_observed_at"] = fx.observed_at.isoformat()
        return attrs

class PreseasonSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Preseason"
    _attr_icon = "mdi:trophy-outline"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator)
        self._attr_unique_id = entry_id + "_preseason"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry_id)}, "name":"MarketInsights", "manufacturer":"MarketInsights"}

    @property
    def native_value(self):
        return self.coordinator.preseason.get("status", "waiting")

    @property
    def extra_state_attributes(self):
        return {k:v for k,v in self.coordinator.preseason.items() if k!="status"}

class ScoreSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:gauge"

    def __init__(self, coordinator, entry_id, coin, metric):
        super().__init__(coordinator)
        self.key = f"crypto:{coin}"
        self.metric = metric
        self._attr_name = f"{COINS[coin]} {metric.replace('_', ' ')}"
        self._attr_unique_id = f"{entry_id}_{coin}_{metric}"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry_id)}, "name":"MarketInsights", "manufacturer":"MarketInsights"}

    @property
    def assessment(self):
        return self.coordinator.preseason.get("analysis", {}).get(self.key, {})

    @property
    def native_value(self):
        return self.assessment.get(self.metric)

    @property
    def extra_state_attributes(self):
        return {k:self.assessment.get(k) for k in ("status","observations","required_observations")}

class IndexSensor(CoordinatorEntity,SensorEntity):
    _attr_has_entity_name=True
    _attr_native_unit_of_measurement="pts"
    _attr_state_class=SensorStateClass.MEASUREMENT
    _attr_icon="mdi:chart-line"
    def __init__(self,coordinator,entry_id,symbol):
        from .providers.yahoo_parser import INDICES
        super().__init__(coordinator)
        self.symbol=symbol
        self._attr_name=INDICES[symbol][0]+" index"
        self._attr_unique_id=entry_id+"_index_"+symbol
        self._attr_device_info={"identifiers":{(DOMAIN,entry_id)},"name":"MarketInsights"}
    @property
    def record(self):
        return (self.coordinator.data or {}).get(self.symbol)
    @property
    def available(self):
        return super().available and self.record is not None
    @property
    def native_value(self):
        return float(self.record[0].price) if self.record else None
    @property
    def extra_state_attributes(self):
        attrs={"instrument_id":"index:"+self.symbol,"source":"yahoo_finance","interval_minutes":30,
               "provider_status":self.coordinator.diagnostics.get(self.symbol,"waiting")}
        if self.record:
            q,m=self.record
            attrs.update({k:v for k,v in m.items() if k!="chart_points"})
            attrs.update({"observed_at":q.observed_at.isoformat(),"received_at":q.received_at.isoformat(),
                          "reference_currency":q.currency,"historical_points":len(m["chart_points"])})
        attrs.update(metadata(index_listing(self.symbol,"yahoo"),provider_state=attrs.get("session_status"),
                              source_ok=self.available and attrs["provider_status"]=="ok"))
        return attrs

class ExternalIndexSensor(IndexSensor):
    @property
    def native_value(self):
        return float(self.record["price"]) if self.record else None
    @property
    def extra_state_attributes(self):
        attrs={"instrument_id":"index:"+self.symbol,"source":"easy_stock","interval_minutes":15,
               "provider_status":self.coordinator.diagnostics.get(self.symbol,"waiting")}
        if self.record:
            attrs.update({k:v for k,v in self.record.items() if k!="price"})
            # Evidence is the source HA state's update time, not the current
            # collector receipt or an independently verified exchange time.
            if self.record.get("market_state") in ("REGULAR","CLOSED","PRE","POST"):
                attrs["market_last_reported_state"]=self.record["market_state"]
                attrs["market_last_reported_source_at"]=self.record.get("source_state_updated_at")
                attrs["market_last_reported_time_kind"]="ha_state_update"
        attrs.update(metadata(index_listing(self.symbol),provider_state=attrs.get("market_state"),
                              source_ok=self.available and attrs["provider_status"]=="ok"))
        return attrs

class CommoditySensor(CoordinatorEntity,SensorEntity):
    _attr_has_entity_name=True
    _attr_state_class=SensorStateClass.MEASUREMENT
    _attr_icon="mdi:chart-line"
    def __init__(self,coordinator,entry_id,symbol):
        from .providers.commodities import COMMODITIES
        super().__init__(coordinator)
        self.symbol=symbol
        self.name_label,self._attr_native_unit_of_measurement=COMMODITIES[symbol]
        self._attr_name=self.name_label+" futures price"
        self._attr_unique_id=entry_id+"_commodity_"+symbol
        self._attr_device_info={"identifiers":{(DOMAIN,entry_id)},"name":"MarketInsights"}
    @property
    def record(self):
        return (self.coordinator.data or {}).get(self.symbol)
    @property
    def available(self):
        return super().available and self.record is not None
    @property
    def native_value(self):
        return self.record["price"] if self.record else None
    @property
    def extra_state_attributes(self):
        attrs={"instrument_id":"commodity:"+self.symbol,"symbol":self.symbol,"commodity_name":self.name_label,
               "source":"easy_stock","interval_minutes":15,"instrument_type":"futures_reference",
               "provider_status":self.coordinator.diagnostics.get(self.symbol,"waiting")}
        if self.record:
            attrs.update({k:v for k,v in self.record.items() if k!="price"})
        attrs.update(metadata(commodity_listing(self.symbol),provider_state=attrs.get("market_state"),
                              source_ok=self.available and attrs["provider_status"]=="ok"))
        return attrs

class InternationalEquitySensor(CoordinatorEntity,SensorEntity):
    _attr_has_entity_name=True
    _attr_state_class=SensorStateClass.MEASUREMENT
    _attr_device_class=SensorDeviceClass.MONETARY
    def __init__(self,coordinator,entry_id,listing):
        super().__init__(coordinator)
        self.listing=listing
        self._attr_name=listing.name+" price"
        self._attr_unique_id=entry_id+"_international_"+listing.instrument_id
        self._attr_native_unit_of_measurement=listing.currency
        self._attr_device_info={"identifiers":{(DOMAIN,entry_id)},"name":"MarketInsights"}
    @property
    def record(self):
        return (self.coordinator.data or {}).get(self.listing.provider_symbol,{})
    @property
    def available(self):
        return super().available and self.record.get("quote") is not None
    @property
    def native_value(self):
        return self.record["quote"]["price"] if self.record.get("quote") else None
    @property
    def extra_state_attributes(self):
        l=self.listing
        q=self.record.get("quote") or {}
        attrs={"instrument_id":l.instrument_id,"symbol":l.symbol,"provider_symbol":l.provider_symbol,
               "instrument_name":l.name,"source":"easy_stock","interval_minutes":15,
               "equity_mode":"international_daily","international_equity":True,
               "provider_status":self.record.get("status","waiting"),
               "daily_analysis":self.record.get("daily_analysis"),"watch_only":False,
               "stock_attention":(self.record.get("daily_analysis") or {}).get("attention")}
        if l.market_id=="SE":
            attrs["daily_signal_analysis"]=self.record.get("daily_signal_analysis")
        attrs.update({k:v for k,v in q.items() if k not in ("price","symbol")})
        attrs.update(metadata(l,provider_state=q.get("market_state"),source_ok=self.available and q.get("session_fresh",False)))
        return attrs
