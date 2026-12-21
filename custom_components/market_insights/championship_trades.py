"""Bounded read-only committed preseason trade projection."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3

from .analysis.signals import STRATEGIES
from .backtest import STEP
from .championship import period
from .championship_state import unpack
from .championship_store import encode
from .portfolio import iso

IDS=frozenset(s.id for s in STRATEGIES)
PAGE_INTERVALS=96

def read_trades(path,season,kind,as_of,strategy,before=None):
    if strategy not in IDS or kind not in ("day","week","month","season"):
        raise ValueError("Invalid filter")
    iso(as_of)
    as_of=as_of.astimezone(timezone.utc)
    if season.official or as_of<=season.start or as_of>season.end or as_of.minute%15 or as_of.second or as_of.microsecond:
        raise ValueError("Invalid report cutoff")
    window=period(season,kind,as_of)
    start=window.start.astimezone(timezone.utc)
    upper=as_of if before is None else before.astimezone(timezone.utc)
    if before is not None:
        iso(before)
    if not start<=upper<=as_of or (upper-start)%STEP:
        raise ValueError("Invalid page cursor")
    lower=max(start,upper-STEP*PAGE_INTERVALS)
    result=[]
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as db,db:
        db.execute("BEGIN")
        run=db.execute("SELECT fingerprint,rules,next_tick FROM runs WHERE season=?",(season.id,)).fetchone()
        if run is None or run[0]!=season.fingerprint or run[1]!=encode(season.rules()) or datetime.fromisoformat(run[2])<as_of:
            raise ValueError("Run unavailable or changed")
        rows=db.execute(
            "SELECT i.at,p.payload,p.digest,p.evidence_digest,i.digest FROM intervals i "
            "LEFT JOIN result_projection p ON i.season=p.season AND i.at=p.at "
            "WHERE i.season=? AND i.at>=? AND i.at<? ORDER BY i.at DESC",
            (season.id,iso(lower),iso(upper)))
        expected=upper-STEP
        for at,payload,digest,linked,evidence in rows:
            if at!=iso(expected) or payload is None or linked!=evidence:
                raise ValueError("Missing or corrupt trade projection")
            event=unpack(payload,digest)
            if event.get("at")!=at or not isinstance(event.get("executions"),list):
                raise ValueError("Invalid trade projection")
            for trade in event["executions"]:
                if trade.get("strategy")!=strategy:
                    continue
                execution=trade.get("execution") or {}
                if execution.get("status")!="filled":
                    raise ValueError("Invalid execution")
                executed=datetime.fromisoformat(execution["executed_at"])
                if executed.utcoffset() is None or not expected-STEP<executed.astimezone(timezone.utc)<=expected:
                    raise ValueError("Invalid execution time")
                result.append({**trade,"committed_at":at})
            expected-=STEP
        if expected!=lower-STEP:
            raise ValueError("Missing committed interval")
    result.sort(key=lambda t:(t["execution"]["executed_at"],t["execution"]["instrument"]),reverse=True)
    return {"schema":1,"run_id":season.id,"source":"committed_simulated_fills",
            "simulation_only":True,"official":False,"currency":"SEK","strategy":strategy,
            "period":kind,"start":iso(start),"report_as_of":iso(as_of),
            "page_start":iso(lower),"page_end":iso(upper),
            "next_before":iso(lower) if lower>start else None,"trades":result}
