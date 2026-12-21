"""Local Swedish listing discovery and opt-in; no provider/network requests."""
from .market_registry import international_listing, configured_international, MAX_SWEDISH

def row(listing, name=None):
    return {"id":listing.provider_symbol,"symbol":listing.symbol,
            "name":name or listing.name,"instrument_id":listing.instrument_id,
            "type":"swedish","mic_code":"XSTO","currency":"SEK"}

def configured_rows(options):
    return [row(l) for l in configured_international(options) if l.market_id=="SE"]

def equity_type_allowed(attrs):
    kind=attrs.get("instrument_type") or attrs.get("quote_type") or attrs.get("quoteType")
    return kind is None or str(kind).casefold() in ("equity","stock","common stock")

def discover(states):
    """One enabled Easy Stock sensor with exact .ST symbol and SEK.
    A suffix is not independent proof of exchange or security type.
    """
    sources={}
    for attrs in states:
        symbol=attrs.get("symbol")
        try:
            listing=international_listing(symbol)
        except ValueError:
            continue
        if listing.market_id=="SE":
            sources.setdefault(symbol,[]).append(attrs)
    result=[]
    for symbol,matches in sources.items():
        if len(matches)!=1 or matches[0].get("currency")!="SEK":
            continue
        a=matches[0]
        if not equity_type_allowed(a):
            continue
        listing=international_listing(symbol)
        name=next((v.strip() for v in (a.get("instrument_name"),a.get("long_name"),a.get("name"),a.get("friendly_name")) if isinstance(v,str) and 0<len(v.strip())<=120),listing.name)
        result.append(row(listing,name))
    return sorted(result,key=lambda r:r["symbol"])

def local_rows(hass):
    from homeassistant.helpers import entity_registry as er
    states=[]
    for item in er.async_get(hass).entities.values():
        if item.platform=="easy_stock" and item.domain=="sensor" and item.disabled_by is None:
            state=hass.states.get(item.entity_id)
            if state is not None:
                states.append(state.attributes)
    return discover(states)

def search(rows, query):
    def fold(s):
        return "".join(c for c in s.casefold() if c.isalnum())
    q=fold(query)
    return [r for r in rows if q and any(q in fold(r[k]) for k in ("id","symbol","name"))][:20]

def updated_options(options, action, symbol, available):
    current=configured_international(options)
    selected=[l.provider_symbol for l in current]
    listing=international_listing(symbol)
    if listing.market_id!="SE":
        raise ValueError("Not a Swedish listing")
    if action=="add":
        if options.get("international_enabled") is not True:
            raise ValueError("Enable international equities first")
        if symbol in selected or len(configured_rows(options))>=MAX_SWEDISH:
            raise ValueError("Already watched or limit reached")
        if not any(r["id"]==symbol for r in available):
            raise ValueError("No matching Easy Stock source")
        selected.append(symbol)
    elif action=="remove":
        if symbol not in selected:
            raise ValueError("Not a watch-only instrument")
        selected.remove(symbol)
    else:
        raise ValueError("Invalid action")
    result={**options,"international_symbols":selected}
    configured_international(result)
    return result
