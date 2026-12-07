"""Read-only, bounded market screening. Scores are not trade signals."""
import asyncio
import math
import time
from datetime import datetime,timezone,timedelta
from .watchlist import valid_id

STABLE={"tether","usd-coin","dai","usds","ethena-usde","paypal-usd","true-usd","first-digital-usd","usdd","frax","global-dollar","world-liberty-financial-usd","usdtb","usd1-wlfi","gemini-dollar","eurc","euro-coin","ripple-usd","united-stables","pax-gold","tether-gold"}
WRAPPED={"wrapped-bitcoin","wrapped-steth","staked-ether","rocket-pool-eth","coinbase-wrapped-btc","binance-bitcoin","wrapped-ether","renzo-restaked-eth","kelp-dao-restaked-eth","wrapped-solana"}
TTL=3600
TREND_TTL=21600

def number(v):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):
        return None
    return float(v)

SCORE_METHOD="momentum_turnover_v2"

def discovery_score(day,week,turnover):
    """Bounded directional screening, not risk-adjusted return or a forecast."""
    clamp=lambda v:max(-1.0,min(1.0,v))
    daily=clamp(day/10)
    weekly=clamp(week/25)
    # Both horizons must confirm positive movement for a volume bonus.
    confirmation=max(0.0,min(daily,weekly))
    bonus=10*max(0.0,min(1.0,turnover/.15))*confirmation
    return round(50+25*daily+15*weekly+bonus,1)

def screen(payload,now):
    if not isinstance(payload,list):
        raise ValueError("Invalid market response")
    result={}
    for row in payload[:100]:
        if not isinstance(row,dict):
            continue
        coin=row.get("id")
        name,symbol=row.get("name"),row.get("symbol")
        if not valid_id(coin) or not isinstance(name,str) or not 1<=len(name)<=120 or not isinstance(symbol,str) or not 1<=len(symbol)<=32:
            continue
        lower=name.lower()
        if symbol.upper() in {"RLUSD","PAXG","XAUT"} or lower in {"united stables","ripple usd","pax gold","tether gold"} or coin in STABLE or coin in WRAPPED or any(x in lower for x in ("wrapped ","bridged ","stablecoin","staked ","restaked ")):
            continue
        cap,volume,price,day,week,hour,rank=(number(row.get(k)) for k in ("market_cap","total_volume","current_price","price_change_percentage_24h_in_currency","price_change_percentage_7d_in_currency","price_change_percentage_1h_in_currency","market_cap_rank"))
        if any(v is None for v in (cap,volume,price,day,week,rank)) or cap<100_000_000 or volume<5_000_000 or price<=0 or not 1<=rank<=100 or rank!=int(rank):
            continue
        try:
            observed=datetime.fromisoformat(row["last_updated"].replace("Z","+00:00"))
            if observed.utcoffset() is None or observed>now or now-observed>timedelta(hours=2):
                continue
        except (ValueError,TypeError,KeyError,AttributeError):
            continue
        turnover=volume/cap
        score=discovery_score(day,week,turnover)
        result[coin]={"id":coin,"name":name,"symbol":symbol.upper(),"rank":int(rank),"price_usd":price,"market_cap_usd":cap,"volume_usd":volume,"change_1h":hour,"change_24h":day,"change_7d":week,"turnover":turnover,"score":score,"observed_at":observed.isoformat()}
    return sorted(result.values(),key=lambda x:(-x["score"],x["rank"],x["id"]))

class DiscoveryCache:
    def __init__(self,client):
        self.client=client
        self.lock=asyncio.Lock()
        self.next_market=0
        self.next_trending=0
        self.rows=[]
        self.trending=set()
        self.updated_at=None
        self.trending_at=None
        self.status="waiting"
        self.trending_status="waiting"

    async def refresh(self):
        if self.lock.locked():
            return
        async with self.lock:
            tick=time.monotonic()
            if tick>=self.next_market:
                self.next_market=tick+TTL
                try:
                    raw=await self.client.discovery_markets()
                    now=datetime.now(timezone.utc)
                    rows=screen(raw,now)
                    if not rows:
                        raise ValueError("No eligible market rows")
                    self.rows=rows
                    self.updated_at=now.isoformat()
                    self.status="ok"
                except Exception:
                    self.status="stale" if self.rows else "unavailable"
            if self.status=="ok" and tick>=self.next_trending:
                self.next_trending=tick+TREND_TTL
                try:
                    raw=await self.client.discovery_trending()
                    coins=raw.get("coins",[]) if isinstance(raw,dict) else []
                    if not isinstance(coins,list):
                        raise ValueError("Invalid trending response")
                    self.trending={r["item"]["id"] for r in coins[:30] if isinstance(r,dict) and isinstance(r.get("item"),dict) and valid_id(r["item"].get("id"))}
                    self.trending_at=datetime.now(timezone.utc).isoformat()
                    self.trending_status="ok"
                except Exception:
                    self.trending_status="stale" if self.trending_at else "unavailable"

    def snapshot(self,watched,now=None):
        now=now or datetime.now(timezone.utc)
        watched=set(watched)
        status=self.status
        trending_status=self.trending_status
        if self.updated_at and now-datetime.fromisoformat(self.updated_at)>timedelta(hours=2):
            status="stale"
        if self.trending_at and now-datetime.fromisoformat(self.trending_at)>timedelta(hours=7):
            trending_status="stale"
        return {"source":"coingecko","status":status,"updated_at":self.updated_at,"trending_status":trending_status,"trending_at":self.trending_at,"universe_limit":100,"eligible_count":len(self.rows),"candidates":[{**r,"trending":r["id"] in self.trending and trending_status=="ok"} for r in self.rows if r["id"] not in watched and (status=="stale" or now-datetime.fromisoformat(r["observed_at"])<=timedelta(hours=2))],"interval_minutes":60,"method":SCORE_METHOD}
