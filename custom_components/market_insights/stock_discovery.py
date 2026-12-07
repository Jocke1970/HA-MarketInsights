"""Small, opt-in post-close NASDAQ scanner. No quote ledger writes."""
import asyncio
import math
from datetime import datetime,time,timedelta
from zoneinfo import ZoneInfo
from .stock_watchlist import NASDAQ_MICS

NY=ZoneInfo("America/New_York")
UNIVERSE=("AMD","INTC","AMZN","GOOGL","META","NFLX","AVGO","PLTR")
MAX_REQUESTS=8

def parse_candidate(symbol,payload,now):
    if not isinstance(payload,dict) or payload.get("symbol")!=symbol or payload.get("mic_code") not in NASDAQ_MICS or payload.get("currency")!="USD" or payload.get("is_market_open") is not False:
        raise ValueError("Unverified closed NASDAQ quote")
    stamp=datetime.fromtimestamp(int(payload["timestamp"]),NY)
    local=now.astimezone(NY)
    if stamp.date()!=local.date() or stamp.time()<time(15,55) or stamp>local:
        raise ValueError("No current regular-close sample")
    price,previous,low,high=(float(payload[k]) for k in ("close","previous_close","low","high"))
    if not all(math.isfinite(x) and x>0 for x in (price,previous,low,high)) or high<low or not low<=price<=high:
        raise ValueError("Invalid prices")
    change=(price/previous-1)*100
    # Intraday final minute range is not a daily trading range.
    score=round(50+50*max(-1,min(1,change/5)),1)
    return {"id":symbol,"symbol":symbol,"name":str(payload.get("name") or symbol)[:120],"mic_code":payload["mic_code"],"price_usd":price,"change_session":change,"score":score,"observed_at":stamp.isoformat(),"fundamentals_status":"not_available","technical_status":"close_momentum_only"}

class StockDiscovery:
    def __init__(self,client,daily_adapter=None):
        self.client=client
        self.daily_adapter=daily_adapter
        self.lock=asyncio.Lock()
        self.day=None
        self.rows=[]
        self.status="waiting"
        self.updated_at=None
        self.errors={}
        self.attempted=0
        self.pending=[]
        self.scan_rows=[]

    async def refresh(self,watched,now=None):
        now=now or datetime.now(NY)
        local=now.astimezone(NY)
        if self.lock.locked() or local.weekday()>=5 or not time(16,15)<=local.time()<time(23,59):
            return
        async with self.lock:
            if self.day!=local.date():
                self.day=local.date()
                self.pending=[s for s in UNIVERSE if s not in watched][:MAX_REQUESTS]
                self.scan_rows=[]
                self.errors={}
                self.attempted=0
                self.status="scanning"
            if not self.pending:
                return
            symbol=self.pending.pop(0)
            self.attempted+=1
            try:
                payload=await self.client.discovery_quote(symbol)
                row=parse_candidate(symbol,payload,now)
                if self.daily_adapter is not None:
                    from .analysis.hybrid import daily_supplement
                    try:
                        daily=daily_supplement(symbol,self.daily_adapter,now)
                    except Exception:
                        daily={"status":"source_unavailable","trend":"unavailable"}
                    row["daily_analysis"]=daily
                    row["technical_status"]="daily_supplement" if daily.get("status")=="ready" else "close_momentum_only"
                self.scan_rows.append(row)
            except Exception as exc:
                self.errors[symbol]="unavailable"
                if getattr(exc,"stop_scan",False):
                    self.pending=[]
            if not self.pending:
                self.rows=self.scan_rows
                self.updated_at=now.isoformat()
                self.status="ok" if self.rows and not self.errors else "partial" if self.rows else "unavailable"

    def snapshot(self,watched,now=None):
        now=now or datetime.now(NY)
        status=self.status
        if self.updated_at and now-datetime.fromisoformat(self.updated_at)>timedelta(days=4):
            status="stale"
        return {"source":"twelve_data","status":status,"updated_at":self.updated_at,"method":"close_momentum_v1","attempted":self.attempted,"errors":self.errors,"candidates":sorted([r for r in self.rows if r["id"] not in watched],key=lambda r:(-r["score"],r["id"])),"universe_limit":len(UNIVERSE)}
