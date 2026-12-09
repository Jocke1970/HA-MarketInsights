"""Bounded local evidence; not a strategy input or a provider scheduler."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime,timedelta,timezone
from pathlib import Path
from .storage import utc_iso
from .providers.client import ProviderError

RETENTION=timedelta(days=7)
MAX_EVENTS=10000

def failure_reason(exc,stage):
    if stage!="provider":
        return "storage" if stage=="quote_storage" else "post_collection"
    if isinstance(exc,ProviderError):
        message=str(exc)
        if "HTTP 429" in message:
            return "rate_limit"
        if message=="CoinGecko request or decoding failed":
            return "transport_or_decode"
        if message=="No valid quotes returned":
            return "no_valid_quotes"
        if message=="Unexpected CoinGecko response":
            return "invalid_response"
        return "provider_error"
    return "unexpected"

class CollectionDiagnostics:
    def __init__(self,directory):
        self.path=Path(directory)/"collection_diagnostics.sqlite3"
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0,1):
                raise RuntimeError("Unsupported collection diagnostics schema")
            db.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, runtime TEXT NOT NULL, poll TEXT NOT NULL, kind TEXT NOT NULL, stamp TEXT NOT NULL, payload TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS events_stamp ON events(stamp)")
            db.execute("PRAGMA user_version=1")

    def record(self,runtime,poll,kind,stamp,payload):
        if kind not in ("runtime_start","poll_start","poll_end"):
            raise ValueError("Invalid collection event")
        encoded=json.dumps(payload,allow_nan=False,separators=(",",":"))
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO events(runtime,poll,kind,stamp,payload) VALUES(?,?,?,?,?)",
                       (runtime,poll,kind,utc_iso(stamp),encoded))
            db.execute("DELETE FROM events WHERE stamp < ?",(utc_iso(stamp-RETENTION),))
            db.execute("DELETE FROM events WHERE id <= (SELECT id FROM events ORDER BY id DESC LIMIT 1 OFFSET ?)",(MAX_EVENTS,))

    def events(self,start,end):
        with closing(sqlite3.connect(self.path)) as db:
            rows=db.execute("SELECT runtime,poll,kind,stamp,payload FROM events WHERE stamp>=? AND stamp<=? ORDER BY stamp,id",
                            (utc_iso(start),utc_iso(end))).fetchall()
        return [{"runtime":r,"poll":p,"kind":k,"at":s,"evidence":json.loads(v)} for r,p,k,s,v in rows]

def gap_window(store,coins,now):
    step=900
    end=int(now.timestamp())//step
    start=end-96
    def stamp(bucket):
        return datetime.fromtimestamp(bucket*step,timezone.utc)
    universe=list(dict.fromkeys(coins))
    absent={}
    for coin in universe:
        quotes=store.history_as_of("crypto:"+coin,"SEK","coingecko",stamp(start),now)
        present={int(q.observed_at.timestamp())//step for q in quotes if q.observed_at<stamp(end)}
        absent[coin]=set(range(start,end))-present
    shared=set.intersection(*absent.values()) if absent else set()
    return {"window_start":stamp(start).isoformat(),"window_end":stamp(end).isoformat(),
            "interval_minutes":15,"active_coins":universe,
            "missing_counts":{c:len(v) for c,v in absent.items()},
            "shared_missing_buckets":[{"start":stamp(k).isoformat(),"end":stamp(k+1).isoformat()} for k in sorted(shared)]}
