"""Atomic incremental preseason checkpoint and immutable interval evidence.

Experimental engine; deliberately not wired to live HA or the official season.
"""
from contextlib import closing
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import json
import sqlite3
import zlib
from .championship_store import encode
from .portfolio import iso
from .backtest import STEP
from .championship_incremental import ReplayState,ordered_input,input_digest

SCHEMA=1

def pack(value):
    raw=encode(value).encode()
    return zlib.compress(raw),sha256(raw).hexdigest()

def unpack(payload,digest):
    raw=zlib.decompress(payload)
    if sha256(raw).hexdigest()!=digest:
        raise ValueError("Corrupt championship payload")
    return json.loads(raw)

class IncrementalChampionshipStore:
    def __init__(self,directory):
        self.path=Path(directory)/"championship_state.sqlite3"
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0,SCHEMA):
                raise RuntimeError("Unsupported incremental championship schema")
            db.execute("CREATE TABLE IF NOT EXISTS runs (season TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, rules TEXT NOT NULL, next_tick TEXT NOT NULL, receipt_count INTEGER NOT NULL, receipt_digest TEXT NOT NULL, state BLOB NOT NULL, state_digest TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS intervals (season TEXT NOT NULL, at TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(season,at))")
            db.execute("PRAGMA user_version=1")

    def advance(self,season,quotes,cutoff):
        """Advance using a complete point-in-time input prefix, never rewrite evidence.

        This first stage reads the prefix to verify its integrity; strategy
        calculations run only for new intervals. Any backdated insertion or
        changed receipt in a committed prefix fails closed.
        """
        if season.official:
            raise ValueError("Official championship is not enabled")
        iso(cutoff)
        cutoff=cutoff.astimezone(timezone.utc)
        if cutoff<=season.start or cutoff>season.end or cutoff.minute%15 or cutoff.second or cutoff.microsecond:
            raise ValueError("Invalid championship cutoff")
        ordered=ordered_input(quotes,season,cutoff)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT fingerprint,rules,next_tick,receipt_count,receipt_digest,state,state_digest FROM runs WHERE season=?",(season.id,)).fetchone()
            if row:
                fingerprint,rules,next_tick,count,digest,payload,state_digest=row
                if fingerprint!=season.fingerprint or rules!=encode(season.rules()):
                    raise ValueError("Season rules are locked")
                state=ReplayState.load(season,unpack(payload,state_digest))
                if iso(state.next_tick)!=next_tick or cutoff<state.next_tick:
                    raise ValueError("Invalid or regressive championship checkpoint")
                previous=state.next_tick-STEP
                prefix=[q for q in ordered if q.received_at<=previous]
                if count!=len(prefix) or digest!=input_digest(prefix):
                    raise ValueError("Committed receipt prefix changed")
            else:
                state=ReplayState(season)
                count=0
                if db.execute("SELECT 1 FROM intervals WHERE season=? LIMIT 1",(season.id,)).fetchone():
                    raise ValueError("Orphan championship intervals")
            cursor=count
            while state.next_tick<cutoff:
                tick=state.next_tick
                begin=cursor
                while cursor<len(ordered) and ordered[cursor].received_at<=tick:
                    cursor+=1
                event=state.step(ordered[begin:cursor])
                payload,digest=pack(event)
                db.execute("INSERT INTO intervals VALUES(?,?,?,?)",(season.id,iso(tick),payload,digest))
            payload,digest=pack(state.dump())
            db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(season) DO UPDATE SET next_tick=excluded.next_tick,receipt_count=excluded.receipt_count,receipt_digest=excluded.receipt_digest,state=excluded.state,state_digest=excluded.state_digest",
                       (season.id,season.fingerprint,encode(season.rules()),iso(state.next_tick),cursor,
                        input_digest(ordered[:cursor]),payload,digest))
            # Verify contiguous exact interval keys before producing standings.
            def steps():
                expected=season.start.astimezone(timezone.utc)
                for at,payload,digest in db.execute("SELECT at,payload,digest FROM intervals WHERE season=? ORDER BY at",(season.id,)):
                    event=unpack(payload,digest)
                    if at!=iso(expected) or event["at"]!=at or expected>=cutoff:
                        raise ValueError("Invalid championship interval sequence")
                    expected+=STEP
                    yield event
                if expected!=cutoff:
                    raise ValueError("Missing championship intervals")
            return state.report(cutoff,ordered,steps(),ordered[cursor:])

    def evidence(self,season_id,at):
        """Return persisted interval evidence; provisional marks are excluded."""
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT payload,digest FROM intervals WHERE season=? AND at=?",(season_id,iso(at))).fetchone()
            return unpack(*row) if row else None
