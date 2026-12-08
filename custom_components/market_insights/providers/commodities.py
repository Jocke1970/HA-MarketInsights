"""Allowlisted Yahoo futures source snapshots; never spot or execution prices."""
from decimal import Decimal
COMMODITIES={
    "GC=F":("Gold","USD/oz t"),
    "SI=F":("Silver","USD/oz t"),
    "PL=F":("Platinum","USD/oz t"),
    "PA=F":("Palladium","USD/oz t"),
    "HG=F":("Copper","USD/lb"),
    "BZ=F":("Brent","USD/bbl"),
    "CL=F":("WTI","USD/bbl"),
    "NG=F":("Natural Gas","USD/MMBtu"),
}

def normalize(symbol,state,attrs,entity_id,updated,received):
    name,unit=COMMODITIES[symbol]
    if attrs.get("symbol")!=symbol or attrs.get("currency")!="USD":
        raise ValueError("Unexpected symbol or currency")
    price,previous=Decimal(str(state)),Decimal(str(attrs.get("previous_close")))
    # Upstream Easy Stock and current charts assume positive prices; reject
    # zero/negative futures explicitly until signed price support is added.
    if not price.is_finite() or not previous.is_finite() or price<=0 or previous<=0:
        raise ValueError("Unsupported nonpositive or invalid futures price")
    if updated.utcoffset() is None or received.utcoffset() is None or updated>received:
        raise ValueError("Invalid source timestamps")
    market=attrs.get("market_state")
    return {"symbol":symbol,"commodity_name":name,"price":float(price),"currency":"USD","price_unit":unit,
            "instrument_type":"futures_reference","identity_status":"allowlisted_symbol_type_unverified",
            "contract_roll_status":"unverified","previous_close":float(previous),
            "change_percent":float((price/previous-1)*100),"market_state":market if market in ("REGULAR","CLOSED","PRE","POST") else "UNKNOWN",
            "price_is_live":attrs.get("price_is_live") is True,"source_entity":entity_id,"source_state_updated_at":updated.isoformat(),
            "received_at":received.isoformat(),"source":"easy_stock","timestamp_kind":"ha_state_update"}
