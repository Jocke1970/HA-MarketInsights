"""Read-only adapter: HA state timestamps are not exchange quote timestamps."""
from decimal import Decimal
from datetime import datetime
from .yahoo_parser import INDICES

def normalize(symbol, state, attrs, entity_id, state_updated, received):
    name,currency,_=INDICES[symbol]
    if attrs.get("symbol")!=symbol or attrs.get("currency")!=currency:
        raise ValueError("Unexpected external instrument")
    price=Decimal(str(state))
    previous=Decimal(str(attrs.get("previous_close")))
    if not price.is_finite() or price<=0 or not previous.is_finite() or previous<=0:
        raise ValueError("Invalid price or baseline")
    if state_updated.utcoffset() is None or received.utcoffset() is None or state_updated>received:
        raise ValueError("Invalid HA timestamps")
    market=attrs.get("market_state")
    return {"symbol":symbol,"index_name":name,"price":str(price),"previous_close":float(previous),
            "change":float(price-previous),"change_percent":float((price/previous-1)*100),
            "reference_currency":currency,"market_state":market if market in ("REGULAR","CLOSED","PRE","POST") else "UNKNOWN",
            "price_is_live":attrs.get("price_is_live") is True,"traded_today":attrs.get("traded_today") is True,
            "source_entity":entity_id,"source_state_updated_at":state_updated.isoformat(),
            "received_at":received.isoformat(),"source":"easy_stock","timestamp_kind":"ha_state_update"}
