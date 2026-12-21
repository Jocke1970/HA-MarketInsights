"""Versioned market catalogue, configuration inventory and conservative session metadata.

No provider requests, calendar inference, new collectors or quote-ID migration.
"""
import re
from dataclasses import dataclass,asdict,replace
from types import MappingProxyType
from zoneinfo import ZoneInfo
from .const import COINS,CONF_COINS,CONF_TWELVE_KEY,TWELVE_SYMBOLS
from .instruments import CRYPTO,CANDIDATES,AssetClass
from .providers.yahoo_parser import INDICES
from .providers.commodities import COMMODITIES
from .stock_watchlist import active_symbols,normalize_stocks,valid_symbol
from .watchlist import normalize

VERSION=1

@dataclass(frozen=True)
class Market:
    id: str
    name: str
    country: str | None
    timezone: str
    reference_currency: str | None
    reference_index: str | None
    exchanges: tuple[str,...]
    session_model: str
    calendar_id: str | None
    calendar_verified: bool=False

def _market(id,name,country,tz,currency,index,exchanges=(),calendar=None):
    ZoneInfo(tz)
    return Market(id,name,country,tz,currency,index,exchanges,"provider_only",calendar)

MARKETS=MappingProxyType({m.id:m for m in (
    _market("US","United States","US","America/New_York","USD","index:^GSPC",("XNAS","XNYS"),"US_equities"),
    _market("SE","Sweden","SE","Europe/Stockholm","SEK","index:^OMX",("XSTO",),"XSTO"),
    _market("DE","Germany","DE","Europe/Berlin","EUR","index:^GDAXI",("XETR",),"XETR"),
    _market("JP","Japan","JP","Asia/Tokyo","JPY","index:^N225",("XTKS",),"XTKS"),
    _market("GB","United Kingdom","GB","Europe/London","GBP","index:^FTSE",("XLON",),"XLON"),
    _market("HK","Hong Kong","HK","Asia/Hong_Kong","HKD","index:^HSI",("XHKG",),"XHKG"),
    Market("CRYPTO","Crypto",None,"UTC",None,None,(),"continuous_24_7",None),
    _market("FX","Foreign exchange",None,"UTC",None,None),
    _market("COMMODITIES","Commodity futures",None,"UTC",None,None),
)})

@dataclass(frozen=True)
class Capability:
    source: str
    snapshot: bool
    intraday_history: str
    daily_history: str
    volume: str
    timestamp_kind: str
    identity_validation: str
    supported_now: bool=True

CAPABILITIES=MappingProxyType({k:v for k,v in (
    ("coingecko",Capability("coingecko",True,"local_observations","on_demand_provider","not_collected","provider_observation","exact_coin_id_currency")),
    ("twelve_data",Capability("twelve_data",True,"local_observations","not_collected","not_collected","provider_bar_close","symbol_currency_mic_for_watchlist")),
    ("easy_stock_index",Capability("easy_stock",True,"local_ha_snapshots","local_cache","not_collected","ha_state_update","symbol_currency")),
    ("yahoo_index",Capability("yahoo_finance",True,"provider_15m_bars","not_collected","not_collected","provider_observation","symbol_currency_type_exchange")),
    ("easy_stock_equity_daily",Capability("easy_stock",True,"not_collected","local_cache","not_collected","ha_state_update","symbol_currency_exchange_type_unverified")),
    ("easy_stock_commodity",Capability("easy_stock",True,"local_ha_snapshots","not_collected","not_collected","ha_state_update","symbol_currency_type_unverified")),
    ("international_equity",Capability("easy_stock",True,"local_ha_snapshots","local_cache","not_collected","ha_state_update","symbol_currency_exchange_type_unverified")),
    ("future_equity",Capability("easy_stock",False,"not_collected","not_collected","not_collected","unavailable","unverified",False)),
)})

@dataclass(frozen=True)
class Listing:
    instrument_id: str
    symbol: str
    name: str
    asset_class: str
    market_id: str
    currency: str
    exchange_mic: str | None
    provider_symbol: str
    capability: str
    candidate_only: bool=False
    price_unit: str | None=None

INDEX_MARKETS={"^OMX":"SE","^GDAXI":"DE","^FTSE":"GB","^GSPC":"US","^NDX":"US",
               "^DJI":"US","^N225":"JP","^HSI":"HK","^VIX":"US"}

def index_listing(symbol,source="easy_stock"):
    name,currency,_=INDICES[symbol]
    capability={"easy_stock":"easy_stock_index","yahoo":"yahoo_index","yahoo_finance":"yahoo_index"}[source]
    # Index vendor/exchange is not assumed to be the local equity exchange MIC.
    return Listing("index:"+symbol,symbol,name,"index",INDEX_MARKETS[symbol],currency,None,symbol,capability,price_unit="pts")

def commodity_listing(symbol):
    name,unit=COMMODITIES[symbol]
    return Listing("commodity:"+symbol,symbol,name,"commodity","COMMODITIES","USD",None,symbol,"easy_stock_commodity",price_unit=unit)

def crypto_listing(coin,symbol=None,name=None):
    base=next((x for x in CRYPTO if x.id=="crypto:"+coin),None)
    return Listing("crypto:"+coin,symbol or (base.symbol if base else coin),
                   name or (base.name if base else coin),"crypto","CRYPTO","SEK",None,coin,"coingecko")

def twelve_listing(symbol,watch=None):
    if symbol in TWELVE_SYMBOLS and "/" in symbol:
        return Listing("fx:"+symbol.replace("/",":"),symbol,symbol,"fx","FX",TWELVE_SYMBOLS[symbol],None,symbol,"twelve_data")
    if not valid_symbol(symbol) or (symbol not in TWELVE_SYMBOLS and watch is None):
        raise ValueError("Unsupported Twelve Data listing")
    base=next((x for x in CANDIDATES if x.id=="equity:XNAS:"+symbol),None)
    mic=watch.get("mic_code","XNAS") if watch else "XNAS"
    return Listing("equity:XNAS:"+symbol,symbol,watch["name"] if watch else base.name if base else symbol,
                   "equity","US","USD",mic,symbol,"twelve_data")

# Explicit listing identities, not fuzzy matches or tradable suggestions.
# Provider symbol and exchange are expected configuration, not verified live.
INTERNATIONAL_CANDIDATES=tuple(Listing("equity:"+mic+":"+symbol,symbol,name,"equity",market,currency,mic,provider,"future_equity",True)
    for market,mic,currency,symbol,name,provider in (
        ("SE","XSTO","SEK","VOLV-B","Volvo B","VOLV-B.ST"),
        ("SE","XSTO","SEK","INVE-B","Investor B","INVE-B.ST"),
        ("SE","XSTO","SEK","SAAB-B","Saab B","SAAB-B.ST"),
        ("SE","XSTO","SEK","ERIC-B","Ericsson B","ERIC-B.ST"),
        ("SE","XSTO","SEK","ATCO-A","Atlas Copco A","ATCO-A.ST"),
        ("DE","XETR","EUR","SAP","SAP","SAP.DE"),
        ("DE","XETR","EUR","SIE","Siemens","SIE.DE"),
        ("JP","XTKS","JPY","7203","Toyota Motor","7203.T"),
        ("JP","XTKS","JPY","6758","Sony Group","6758.T"),
    ))

INTERNATIONAL_LISTINGS=MappingProxyType({c.provider_symbol:replace(c,capability="international_equity",candidate_only=False)
                                       for c in INTERNATIONAL_CANDIDATES})

MAX_SWEDISH=20
SWEDISH_SYMBOL=re.compile(r"[A-Z0-9][A-Z0-9]{0,11}(?:-[A-Z0-9]{1,6})?\.ST")

def international_listing(symbol):
    """Stable expected identity, not proof of exchange/type."""
    if not isinstance(symbol,str):
        raise ValueError("Invalid international symbol")
    if symbol in INTERNATIONAL_LISTINGS:
        return INTERNATIONAL_LISTINGS[symbol]
    if not SWEDISH_SYMBOL.fullmatch(symbol):
        raise ValueError("Invalid international symbol")
    ticker=symbol[:-3]
    return Listing("equity:XSTO:"+ticker,ticker,ticker,"equity","SE","SEK","XSTO",
                   symbol,"international_equity")

def configured_international(options):
    selected=options.get("international_symbols",[])
    if not isinstance(selected,list) or len(selected)>MAX_SWEDISH+4 or any(not isinstance(s,str) for s in selected):
        raise ValueError("Invalid international symbol selection")
    listings=[international_listing(s) for s in dict.fromkeys(selected)]
    if sum(l.market_id=="SE" for l in listings)>MAX_SWEDISH:
        raise ValueError("Swedish watchlist limit exceeded")
    return listings

def enabled_international(options):
    listings=configured_international(options)
    return listings if options.get("international_enabled",False) is True else []

def session_metadata(market_id,source,*,provider_state=None,market_open=None,source_ok=False):
    """Separate trading schedule evidence from source data freshness."""
    market=MARKETS[market_id]
    if market.session_model=="continuous_24_7":
        return {"market_session_state":"open","market_session_basis":"continuous_schedule"}
    state="unknown"
    basis="none"
    if source_ok:
        if source=="twelve_data" and type(market_open) is bool:
            state="open" if market_open else "closed"
            basis="provider_reported"
        elif source=="easy_stock" and provider_state in ("REGULAR","CLOSED","PRE","POST"):
            state={"REGULAR":"open","CLOSED":"closed","PRE":"pre_market","POST":"post_market"}[provider_state]
            basis="provider_reported"
        elif source=="yahoo_finance" and provider_state in ("closed_weekend","outside_reported_session"):
            state=provider_state
            basis="provider_session_bounds"
    return {"market_session_state":state,"market_session_basis":basis}

def metadata(listing,**session):
    market=MARKETS[listing.market_id]
    cap=CAPABILITIES[listing.capability]
    return {"market_id":market.id,"market_country":market.country,"market_timezone":market.timezone,
            "market_reference_index":market.reference_index,"expected_exchange_mic":listing.exchange_mic,
            "market_quote_currency":listing.currency,"market_calendar_id":market.calendar_id,
            "market_calendar_verified":market.calendar_verified,"market_identity_validation":cap.identity_validation,
            **session_metadata(market.id,cap.source,**session)}

def registry_snapshot(options):
    """Inventory mirrors existing opt-in collectors. No credentials in output."""
    core=options.get(CONF_COINS,list(COINS))
    watch=normalize(options.get("watchlist",[]),core)
    stocks=normalize_stocks(options.get("stock_watchlist",[]))
    active_twelve=set(active_symbols(options)) if options.get(CONF_TWELVE_KEY,"").strip() else set()
    index_source=options.get("index_source","disabled")
    enabled_indices=set(options.get("index_symbols",list(INDICES))) if index_source in ("easy_stock","yahoo") else set()
    enabled_commodities=set(options.get("commodity_symbols",list(COMMODITIES))) if options.get("commodities_enabled",False) else set()
    rows=[]
    def add(listing,enabled,*,role="monitoring",supplements=()):
        rows.append({**asdict(listing),"enabled":bool(enabled),"role":role,
                     "source_capability":asdict(CAPABILITIES[listing.capability]),
                     "supplements":[asdict(CAPABILITIES[c]) for c in supplements],
                     "collection_status":"configured" if enabled else "not_enabled"})
    for coin in COINS:
        add(crypto_listing(coin),coin in core,role="preseason_core")
    for coin,row in watch.items():
        add(crypto_listing(coin,row["symbol"],row["name"]),True,role="watch_only")
    for symbol in dict.fromkeys([*TWELVE_SYMBOLS,*stocks]):
        listing=twelve_listing(symbol,stocks.get(symbol))
        supplement=("easy_stock_equity_daily",) if listing.asset_class=="equity" and options.get("equity_mode")=="hybrid" else ()
        add(listing,symbol in active_twelve,role="watch_only" if symbol in stocks else "monitoring",supplements=supplement)
    for symbol in INDICES:
        add(index_listing(symbol,index_source if index_source in ("easy_stock","yahoo") else "easy_stock"),symbol in enabled_indices)
    for symbol in COMMODITIES:
        add(commodity_listing(symbol),symbol in enabled_commodities)
    enabled_global={l.provider_symbol for l in enabled_international(options)}
    for candidate in INTERNATIONAL_CANDIDATES:
        listing=INTERNATIONAL_LISTINGS[candidate.provider_symbol]
        enabled=listing.provider_symbol in enabled_global
        add(listing if enabled else candidate,enabled,role="monitoring" if enabled else "future_candidate")
    for listing in enabled_international(options):
        if listing.provider_symbol not in INTERNATIONAL_LISTINGS:
            add(listing,True,role="monitoring")
    markets=[]
    for market in MARKETS.values():
        members=[r for r in rows if r["market_id"]==market.id]
        markets.append({**asdict(market),"enabled":any(r["enabled"] for r in members),
                        "configured_instruments":sum(r["enabled"] for r in members),
                        "candidate_instruments":sum(r["candidate_only"] for r in members)})
    return {"schema":VERSION,"markets":markets,"instruments":rows,"session_status":"not_aggregated",
            "calendar_status":"not_authoritative","official_championship_enabled":False}
