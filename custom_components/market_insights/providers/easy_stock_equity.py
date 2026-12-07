"""Read-only Easy Stock v0.6.0 equity candidates and daily cache adapter.

Yahoo symbol and currency are checked, but v0.6.0 does not expose
exchange or instrument type. Never imply verified NASDAQ identity.
"""
from datetime import date, datetime
from math import isfinite
from zoneinfo import ZoneInfo
from ..stock_watchlist import valid_symbol

NY=ZoneInfo("America/New_York")

def positive(value):
    if isinstance(value,bool):
        raise ValueError("Invalid price")
    try:
        v=float(value)
    except (TypeError,ValueError,OverflowError):
        raise ValueError("Invalid price") from None
    if not isfinite(v) or v<=0:
        raise ValueError("Invalid price")
    return v

def normalize_equity(symbol,state,attrs,entity_id,state_updated,received):
    if not valid_symbol(symbol) or attrs.get("symbol")!=symbol or attrs.get("currency")!="USD":
        raise ValueError("Unexpected equity candidate")
    if state_updated.utcoffset() is None or received.utcoffset() is None or state_updated>received:
        raise ValueError("Invalid HA timestamps")
    price=positive(state)
    previous=positive(attrs.get("previous_close"))
    market=attrs.get("market_state")
    name=attrs.get("long_name")
    return {"symbol":symbol,"name":name[:120] if isinstance(name,str) and name else symbol,
            "price":price,"previous_close":previous,"change_percent":(price/previous-1)*100,
            "currency":"USD","source":"easy_stock","source_entity":entity_id,
            "source_state_updated_at":state_updated.isoformat(),"received_at":received.isoformat(),
            "timestamp_kind":"ha_state_update","identity_status":"unverified_exchange_and_type",
            "market_state":market if market in ("REGULAR","CLOSED","PRE","POST") else "UNKNOWN"}

def completed_daily_history(symbol,payload,now):
    """Conservative: exclude current exchange date even after close.
    No manufactured timestamps, interpolation or adjustment claims.
    """
    if not valid_symbol(symbol) or now.utcoffset() is None or not isinstance(payload,dict) or payload.get("symbol")!=symbol:
        raise ValueError("Unexpected daily history")
    rows=payload.get("history")
    if not isinstance(rows,list) or len(rows)>2000:
        raise ValueError("Invalid daily history")
    today=now.astimezone(NY).date()
    result={}
    for row in rows:
        if not isinstance(row,(list,tuple)) or len(row)!=2 or not isinstance(row[0],str):
            raise ValueError("Invalid daily row")
        day=date.fromisoformat(row[0])
        if day.isoformat()!=row[0]:
            raise ValueError("Invalid daily date")
        if day>=today:
            continue
        if day.weekday()>=5:
            raise ValueError("Unexpected weekend equity observation")
        price=positive(row[1])
        if day in result and result[day]!=price:
            raise ValueError("Conflicting daily closes")
        result[day]=price
    return {"symbol":symbol,"currency":"USD","source":"easy_stock","timeframe":"1d",
            "identity_status":"unverified_exchange_and_type","adjustment_status":"unknown",
            "points":[{"date":day.isoformat(),"close":result[day]} for day in sorted(result)[-365:]],
            "current_exchange_date_excluded":today.isoformat()}

def select_source(symbol,records):
    """Reject ambiguous configured entities; no fallback to another listing."""
    matches=[r for r in records if r.get("symbol")==symbol]
    if len(matches)!=1:
        raise ValueError("Missing or ambiguous source")
    return matches[0]
