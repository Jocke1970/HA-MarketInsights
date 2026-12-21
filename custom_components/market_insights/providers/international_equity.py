"""Strict international local snapshot and completed daily history normalization."""
from datetime import date
from zoneinfo import ZoneInfo
from .easy_stock_equity import positive
from ..market_registry import international_listing,MARKETS
from ..swedish_watchlist import equity_type_allowed

def _check(listing):
    if international_listing(listing.provider_symbol)!=listing:
        raise ValueError("Unregistered listing")

def normalize(listing,state,attrs,entity_id,updated,now):
    _check(listing)
    if attrs.get("symbol")!=listing.provider_symbol or attrs.get("currency")!=listing.currency or (listing.market_id=="SE" and not equity_type_allowed(attrs)):
        raise ValueError("Unexpected symbol or currency")
    if updated.utcoffset() is None or now.utcoffset() is None or updated>now:
        raise ValueError("Invalid source timestamps")
    price,previous=positive(state),positive(attrs.get("previous_close"))
    market=attrs.get("market_state")
    return {"symbol":listing.provider_symbol,"currency":listing.currency,"price":price,
            "previous_close":previous,"change_percent":(price/previous-1)*100,
            "source_entity":entity_id,"source_state_updated_at":updated.isoformat(),
            "received_at":now.isoformat(),"timestamp_kind":"ha_state_update",
            "identity_status":"unverified_exchange_and_type",
            "market_state":market if market in ("REGULAR","CLOSED","PRE","POST") else "UNKNOWN",
            "price_is_live":attrs.get("price_is_live") is True,
            "session_fresh":(now-updated).total_seconds()<=2700}

def daily_history(listing,symbol,currency,rows,now):
    _check(listing)
    if symbol!=listing.provider_symbol or currency!=listing.currency or now.utcoffset() is None or not isinstance(rows,list) or len(rows)>2000:
        raise ValueError("Unexpected daily source")
    today=now.astimezone(ZoneInfo(MARKETS[listing.market_id].timezone)).date()
    result={}
    for row in rows:
        if not isinstance(row,(tuple,list)) or len(row)!=2 or not isinstance(row[0],str):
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
    return {"symbol":symbol,"currency":currency,"source":"easy_stock","timeframe":"1d",
            "identity_status":"unverified_exchange_and_type","adjustment_status":"unknown",
            "points":[{"date":d.isoformat(),"close":result[d]} for d in sorted(result)[-365:]],
            "current_exchange_date_excluded":today.isoformat()}

def _build_record(listing,states,caches,now):
    """Quote and daily history have independent availability and validation."""
    from ..analysis.daily_equity import assess_daily
    result={"status":"missing_source","quote":None,"history":None,
            "daily_analysis":{"status":"source_unavailable","currency":listing.currency,"timeframe":"1d","source":"easy_stock"}}
    if len(states)>1 or len(caches)>1:
        result["status"]="ambiguous_source"
        return result
    if len(states)==1:
        state,attrs,entity,updated=states[0]
        try:
            result["quote"]=normalize(listing,state,attrs,entity,updated,now)
            result["status"]="ok"
        except (ValueError,TypeError,ArithmeticError):
            result["status"]="invalid_source"
            # Identity conflict blocks both; missing price alone must not block daily.
            if attrs.get("symbol")!=listing.provider_symbol or attrs.get("currency")!=listing.currency or (listing.market_id=="SE" and not equity_type_allowed(attrs)):
                return result
    if len(caches)==1:
        symbol,currency,rows=caches[0]
        try:
            history=daily_history(listing,symbol,currency,rows,now)
            result["daily_analysis"]=assess_daily(history,now,listing=listing)
            result["history"]=history
        except (ValueError,TypeError,ArithmeticError):
            result["daily_analysis"]["status"]="invalid_source"
    return result


def build_record(listing,states,caches,now):
    result=_build_record(listing,states,caches,now)
    if listing.market_id=="SE":
        from ..analysis.swedish_daily import assess_swedish_daily
        result["daily_signal_analysis"]=assess_swedish_daily(
            listing,result["daily_analysis"],result["history"],result["quote"],now)
    return result
