"""Small, opt-in post-close NASDAQ scanner. No quote ledger writes."""
import asyncio
from copy import deepcopy
import math
from datetime import date,datetime,time,timedelta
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
    if stamp.date()!=local.date() or not time(15,55)<=stamp.time()<=time(16,0) or stamp>local:
        raise ValueError("No current regular-close sample")
    price,previous,low,high=(float(payload[k]) for k in ("close","previous_close","low","high"))
    if not all(math.isfinite(x) and x>0 for x in (price,previous,low,high)) or high<low or not low<=price<=high:
        raise ValueError("Invalid prices")
    change=(price/previous-1)*100
    # Intraday final minute range is not a daily trading range.
    score=round(50+50*max(-1,min(1,change/5)),1)
    return {"id":symbol,"symbol":symbol,"name":str(payload.get("name") or symbol)[:120],"mic_code":payload["mic_code"],"price_usd":price,"change_session":change,"score":score,"observed_at":stamp.isoformat(),"fundamentals_status":"not_available","technical_status":"close_momentum_only"}

CACHE_SCHEMA=2
TERMINAL={"ok","partial","empty","unavailable"}
ERROR_CODES={"unavailable","interrupted","legacy_reservation"}

def _day(value):
    if not isinstance(value,str):
        raise ValueError("Invalid scan day")
    d=date.fromisoformat(value)
    if d.isoformat()!=value or d.weekday()>=5:
        raise ValueError("Invalid scan day")
    return d

def _stamp(value):
    if not isinstance(value,str):
        raise ValueError("Invalid timestamp")
    stamp=datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("Naive timestamp")
    return stamp

def _number(value):
    return type(value) in (float,int) and math.isfinite(value)

def _json_value(value):
    if value is None or isinstance(value,(str,bool)):
        return True
    if _number(value):
        return True
    if isinstance(value,list):
        return all(_json_value(v) for v in value)
    if isinstance(value,dict):
        return all(isinstance(k,str) and _json_value(v) for k,v in value.items())
    return False

def _rows(rows,day):
    if not isinstance(rows,list) or len(rows)>MAX_REQUESTS:
        raise ValueError("Invalid rows")
    seen=set()
    for row in rows:
        if not isinstance(row,dict) or not _json_value(row):
            raise ValueError("Invalid row")
        symbol=row["id"]
        stamp=_stamp(row["observed_at"]).astimezone(NY)
        if (symbol not in UNIVERSE or symbol in seen or row["symbol"]!=symbol
            or row["mic_code"] not in NASDAQ_MICS or not isinstance(row["name"],str)
            or not 1<=len(row["name"])<=120
            or not _number(row["price_usd"]) or row["price_usd"]<=0
            or not _number(row["change_session"]) or not _number(row["score"])
            or row["score"]!=round(50+50*max(-1,min(1,row["change_session"]/5)),1)
            or stamp.date()!=day or not time(15,55)<=stamp.time()<=time(16)
            or row["fundamentals_status"]!="not_available"
            or row["technical_status"] not in ("close_momentum_only","daily_supplement")):
            raise ValueError("Invalid candidate")
        daily=row.get("daily_analysis")
        if "daily_analysis" in row:
            if (not isinstance(daily,dict) or daily.get("status") not in
                ("ready","warming_up","stale","source_unavailable")
                or daily.get("symbol",symbol)!=symbol or daily.get("currency","USD")!="USD"
                or daily.get("trend") not in ("bullish","bearish","mixed","unavailable")
                or ("indicators" in daily and not isinstance(daily["indicators"],dict))):
                raise ValueError("Invalid daily supplement")
            if (daily["status"]=="ready")!=(row["technical_status"]=="daily_supplement"):
                raise ValueError("Inconsistent daily supplement")
        elif row["technical_status"]!="close_momentum_only":
            raise ValueError("Missing daily supplement")
        seen.add(symbol)
    return seen

def _reservations(data):
    day=_day(data["day"])
    attempted=data["attempted"]
    pending=data["pending"]
    if (type(attempted) is not int or not 0<=attempted<=MAX_REQUESTS
        or not isinstance(pending,list) or any(s not in UNIVERSE for s in pending)
        or len(set(pending))!=len(pending) or attempted+len(pending)>MAX_REQUESTS):
        raise ValueError("Invalid persisted reservations")
    return day,attempted,pending

def _validate(data):
    day,attempted,pending=_reservations(data)
    if type(data.get("schema")) is not int or data["schema"]!=CACHE_SCHEMA:
        raise ValueError("Unsupported discovery cache schema")
    rows=data["scan_rows"]
    seen=_rows(rows,day)
    errors=data["errors"]
    status=data["status"]
    if (not isinstance(errors,dict) or any(
        (k not in UNIVERSE and k!="restart") or v not in ERROR_CODES
        or (k=="restart")!=(v=="legacy_reservation") for k,v in errors.items())
        or seen.intersection(errors) or set(pending).intersection(seen|set(errors))
        or len(seen)+len(set(errors)-{"restart"})>attempted
        or ("restart" not in errors and len(seen)+len(errors)!=attempted)
        or status not in TERMINAL|{"scanning"}
        or (status in TERMINAL and pending)
        or (status in ("ok","partial") and not rows)
        or (status in ("empty","unavailable") and rows)
        or (status=="ok" and errors)
        or (status=="partial" and not errors)
        or (status=="empty" and attempted)
        or (status=="unavailable" and not attempted)):
        raise ValueError("Invalid scan progress")
    updated=data["scan_updated_at"]
    if updated is not None and _stamp(updated).astimezone(NY).date()<day:
        raise ValueError("Invalid scan timestamp")
    if updated is None and (rows or (attempted and "restart" not in errors)):
        raise ValueError("Missing scan timestamp")
    result=data["last_result"]
    if result is not None:
        if not isinstance(result,dict):
            raise ValueError("Invalid last result")
        result_day=_day(result["day"])
        if (result_day>day or result["status"] not in ("ok","partial")
            or not _rows(result["rows"],result_day)
            or _stamp(result["updated_at"]).astimezone(NY).date()<result_day):
            raise ValueError("Invalid last result")
        if result_day==day and (status!=result["status"] or rows!=result["rows"]
                                or updated!=result["updated_at"]):
            raise ValueError("Inconsistent last result")
    if status in ("ok","partial") and (result is None or result["day"]!=day.isoformat()):
        raise ValueError("Missing completed result")

class StockDiscovery:
    def __init__(self,client,daily_adapter=None):
        self.client=client
        self.daily_adapter=daily_adapter
        self.lock=asyncio.Lock()
        self.day=None
        self.rows=[]
        self.status="waiting"
        self.updated_at=None
        self.scan_updated_at=None
        self.errors={}
        self.attempted=0
        self.pending=[]
        self.scan_rows=[]
        self.last_result=None
        self.persistence=None

    def _publish(self):
        self.rows=deepcopy(self.last_result["rows"]) if self.last_result else []
        self.updated_at=self.last_result["updated_at"] if self.last_result else None

    def _storage_error(self):
        self.pending=[]
        self.status="storage_error"

    async def restore(self):
        if self.persistence is None:
            return
        try:
            data=await self.persistence.async_load()
            if data is None:
                return
            # The HA Store envelope stays at version 1; migrate its legacy payload.
            legacy="schema" not in data
            if legacy:
                day,attempted,pending=_reservations(data)
                data={"schema":CACHE_SCHEMA,"day":day.isoformat(),
                      "attempted":attempted,"pending":pending,"scan_rows":[],
                      "errors":{"restart":"legacy_reservation"} if attempted else {},
                      "status":"scanning" if pending else "unavailable" if attempted else "empty",
                      "scan_updated_at":None,"last_result":None}
            _validate(data)
            self.day,self.attempted,self.pending=_reservations(data)
            self.scan_rows=data["scan_rows"]
            self.errors=data["errors"]
            self.status=data["status"]
            self.scan_updated_at=data["scan_updated_at"]
            self.last_result=data["last_result"]
            self._publish()
            # A crash after the final reservation must not leave the scan open.
            if self.status=="scanning" and not self.pending:
                previous_result=self.last_result
                self._finish(_stamp(self.scan_updated_at))
                await self._save_progress(previous_result)
            elif legacy:
                await self._save_progress(self.last_result)
        except Exception:
            self.day=datetime.now(NY).date()
            self.attempted=MAX_REQUESTS
            self._storage_error()

    def _data(self):
        return {"schema":CACHE_SCHEMA,"day":self.day.isoformat(),
                "attempted":self.attempted,"pending":self.pending,
                "scan_rows":self.scan_rows,"errors":self.errors,"status":self.status,
                "scan_updated_at":self.scan_updated_at,"last_result":self.last_result}

    async def reserve(self):
        data=deepcopy(self._data())
        _validate(data)
        if self.persistence is not None:
            await self.persistence.async_save(data)

    def _finish(self,now):
        self.scan_updated_at=now.isoformat()
        self.status=("partial" if self.errors else "ok") if self.scan_rows else (
            "unavailable" if self.attempted else "empty")
        if self.scan_rows:
            self.last_result={"day":self.day.isoformat(),"status":self.status,
                              "updated_at":self.scan_updated_at,"rows":deepcopy(self.scan_rows)}

    async def _save_progress(self,previous_result):
        try:
            await self.reserve()
        except Exception:
            self.last_result=previous_result
            self._storage_error()
            return False
        self._publish()
        return True

    async def refresh(self,watched,now=None):
        now=now or datetime.now(NY)
        local=now.astimezone(NY)
        if self.lock.locked() or local.weekday()>=5 or not time(16,15)<=local.time()<time(23,59):
            return
        async with self.lock:
            if self.day is not None and self.day>local.date():
                return
            if self.day!=local.date():
                self.day=local.date()
                self.pending=[s for s in UNIVERSE if s not in watched][:MAX_REQUESTS]
                self.scan_rows=[]
                self.errors={}
                self.attempted=0
                self.status="scanning"
                self.scan_updated_at=now.isoformat()
            if self.status!="scanning":
                return
            previous_result=self.last_result
            self.pending=[s for s in self.pending if s not in watched]
            if not self.pending:
                self._finish(now)
                await self._save_progress(previous_result)
                return
            symbol=self.pending.pop(0)
            self.attempted+=1
            # Durable reservation includes a pessimistic outcome. On restart it
            # remains interrupted rather than issuing the reserved request again.
            self.errors[symbol]="interrupted"
            self.scan_updated_at=now.isoformat()
            if not await self._save_progress(previous_result):
                return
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
                _rows([row],self.day)
                self.scan_rows.append(row)
                self.errors.pop(symbol)
            except Exception as exc:
                self.errors[symbol]="unavailable"
                if getattr(exc,"stop_scan",False):
                    self.pending=[]
            self.scan_updated_at=now.isoformat()
            if not self.pending:
                self._finish(now)
            await self._save_progress(previous_result)

    def snapshot(self,watched,now=None):
        now=now or datetime.now(NY)
        result=self.last_result
        local=now.astimezone(NY)
        # No exchange holiday calendar: this is scan freshness, not a live quote.
        due=local.date()
        if local.time()<time(16,15):
            due-=timedelta(days=1)
        while due.weekday()>=5:
            due-=timedelta(days=1)
        freshness="missing"
        if result:
            stamp=_stamp(result["updated_at"])
            freshness="current" if (
                self.day.isoformat()==result["day"] and self.status in ("ok","partial")
                and due.isoformat()<=result["day"]
                and timedelta(0)<=now-stamp<=timedelta(days=4)) else "stale"
        status="stale" if freshness=="stale" and self.status!="storage_error" else self.status
        return {"source":"twelve_data","scan_day":self.day.isoformat() if self.day else None,
                "status":status,"scan_status":self.status,"freshness":freshness,
                "updated_at":self.updated_at,"scan_updated_at":self.scan_updated_at,
                "result_day":result["day"] if result else None,
                "result_status":result["status"] if result else None,
                "method":"close_momentum_v1","attempted":self.attempted,
                "errors":dict(self.errors),"candidates":sorted(
                    deepcopy([row for row in self.rows if row["id"] not in watched]),
                    key=lambda row:(-row["score"],row["id"])),
                "universe_limit":len(UNIVERSE)}
