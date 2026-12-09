"""Atomic incremental preseason checkpoint and immutable interval evidence.

Preseason only; official season remains disabled.
"""
from contextlib import closing
from datetime import datetime,timezone,timedelta
from dataclasses import asdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import sqlite3
import zlib
from .championship_store import encode
from .championship import period,completed_standings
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
        self._audited=set()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0,SCHEMA):
                raise RuntimeError("Unsupported incremental championship schema")
            db.execute("CREATE TABLE IF NOT EXISTS runs (season TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, rules TEXT NOT NULL, next_tick TEXT NOT NULL, receipt_count INTEGER NOT NULL, receipt_digest TEXT NOT NULL, state BLOB NOT NULL, state_digest TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS intervals (season TEXT NOT NULL, at TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(season,at))")
            db.execute("CREATE TABLE IF NOT EXISTS terminal (season TEXT PRIMARY KEY, receipt_digest TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS period_archive (season TEXT NOT NULL, kind TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(season,kind,start,end))")
            db.execute("CREATE TABLE IF NOT EXISTS result_projection (season TEXT NOT NULL, at TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL, evidence_digest TEXT NOT NULL, PRIMARY KEY(season,at))")
            db.execute("PRAGMA user_version=1")

    @staticmethod
    def _projection(event):
        return {"at":event["at"],"snapshots":event["snapshots"],
                "executions":[t for t in event["executions"] if t["execution"]["status"]=="filled"]}

    def _write_projection(self,db,season_id,event,evidence_digest):
        payload,digest=pack(self._projection(event))
        db.execute("INSERT INTO result_projection VALUES(?,?,?,?,?)",
                   (season_id,event["at"],payload,digest,evidence_digest))

    def _audit_projection(self,db,season_id):
        """Check evidence and projection, migrate missing legacy projections only."""
        for at,payload,digest,compact,compact_digest,linked in db.execute(
            "SELECT i.at,i.payload,i.digest,p.payload,p.digest,p.evidence_digest "
            "FROM intervals i LEFT JOIN result_projection p ON p.season=i.season AND p.at=i.at "
            "WHERE i.season=? ORDER BY i.at",(season_id,)):
            event=unpack(payload,digest)
            if event["at"]!=at:
                raise ValueError("Invalid championship evidence key")
            if compact is None:
                self._write_projection(db,season_id,event,digest)
            elif linked!=digest or unpack(compact,compact_digest)!=self._projection(event):
                raise ValueError("Corrupt championship result projection")
        if db.execute("SELECT 1 FROM result_projection p LEFT JOIN intervals i "
                      "ON i.season=p.season AND i.at=p.at WHERE p.season=? AND i.at IS NULL LIMIT 1",
                      (season_id,)).fetchone():
            raise ValueError("Orphan championship projection")

    def audit(self,season_id):
        """Full journal/projection audit; no strategy recalculation."""
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            self._audit_projection(db,season_id)
        self._audited.add(season_id)


    def next_tick(self,season):
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT fingerprint,next_tick FROM runs WHERE season=?",(season.id,)).fetchone()
            if row:
                if row[0]!=season.fingerprint:
                    raise ValueError("Season rules are locked")
                return datetime.fromisoformat(row[1])
            return season.start.astimezone(timezone.utc)

    def archives(self,season_id):
        with closing(sqlite3.connect(self.path)) as db:
            return [json.loads(row[0]) for row in db.execute(
                "SELECT payload FROM period_archive WHERE season=? ORDER BY end,kind",(season_id,))]

    def _archive(self,db,season,report,cutoff):
        # Only committed boundaries, except the sealed final season boundary.
        for kind in ("day","week","month","season"):
            row=db.execute("SELECT MAX(end) FROM period_archive WHERE season=? AND kind=?",
                           (season.id,kind)).fetchone()
            cursor=datetime.fromisoformat(row[0]) if row[0] else season.start
            while cursor<season.end:
                w=period(season,kind,cursor)
                end=w.end.astimezone(timezone.utc)
                if end>cutoff or (end==cutoff and cutoff!=season.end):
                    break
                table=completed_standings(season,report,kind,end)
                db.execute("INSERT INTO period_archive VALUES(?,?,?,?,?)",
                           (season.id,kind,table.start,table.end,encode(asdict(table))))
                cursor=end


    def advance(self,season,quotes,cutoff,*,compact=False):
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
            if season.id not in self._audited or not compact:
                self._audit_projection(db,season.id)
            cursor=count
            while state.next_tick<cutoff:
                tick=state.next_tick
                begin=cursor
                while cursor<len(ordered) and ordered[cursor].received_at<=tick:
                    cursor+=1
                event=state.step(ordered[begin:cursor])
                payload,digest=pack(event)
                db.execute("INSERT INTO intervals VALUES(?,?,?,?)",(season.id,iso(tick),payload,digest))
                self._write_projection(db,season.id,event,digest)
            payload,digest=pack(state.dump())
            db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(season) DO UPDATE SET next_tick=excluded.next_tick,receipt_count=excluded.receipt_count,receipt_digest=excluded.receipt_digest,state=excluded.state,state_digest=excluded.state_digest",
                       (season.id,season.fingerprint,encode(season.rules()),iso(state.next_tick),cursor,
                        input_digest(ordered[:cursor]),payload,digest))
            # Verify contiguous exact interval keys before producing standings.
            def steps():
                expected=season.start.astimezone(timezone.utc)
                if compact:
                    # Read only result projections and linked journal digests;
                    # full evidence is checked on first use/restart or explicit audit.
                    rows=db.execute("SELECT i.at,p.payload,p.digest,i.digest,p.evidence_digest "
                                    "FROM intervals i LEFT JOIN result_projection p "
                                    "ON i.season=p.season AND i.at=p.at WHERE i.season=? ORDER BY i.at",(season.id,))
                else:
                    rows=db.execute("SELECT at,payload,digest,digest,digest FROM intervals WHERE season=? ORDER BY at",(season.id,))
                for at,payload,digest,original,linked in rows:
                    if payload is None or original!=linked:
                        raise ValueError("Corrupt championship projection link")
                    event=unpack(payload,digest)
                    if at!=iso(expected) or event["at"]!=at or expected>=cutoff:
                        raise ValueError("Invalid championship interval sequence")
                    expected+=STEP
                    yield event
                if expected!=cutoff:
                    raise ValueError("Missing championship intervals")
            final_receipts=ordered[cursor:]
            sealed=db.execute("SELECT receipt_digest,payload,digest FROM terminal WHERE season=?",
                              (season.id,)).fetchone()
            if sealed and (cutoff!=season.end or sealed[0]!=input_digest(ordered)):
                raise ValueError("Sealed season receipt prefix changed")
            if cutoff==season.end:
                event=deepcopy(state).step(final_receipts,preview=True)
                payload,digest=pack(event)
                if sealed:
                    if unpack(sealed[1],sealed[2])!=unpack(payload,digest):
                        raise ValueError("Sealed season valuation changed")
                else:
                    db.execute("INSERT INTO terminal VALUES(?,?,?,?)",
                               (season.id,input_digest(ordered),payload,digest))
            report=state.report(cutoff,ordered,steps(),final_receipts)
            self._archive(db,season,report,cutoff)
        self._audited.add(season.id)
        return report

    def evidence(self,season_id,at):
        """Return persisted interval evidence; provisional marks are excluded."""
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT payload,digest FROM intervals WHERE season=? AND at=?",(season_id,iso(at))).fetchone()
            if not row:
                row=db.execute("SELECT payload,digest FROM terminal WHERE season=?",(season_id,)).fetchone()
                if row:
                    event=unpack(*row)
                    return event if event["at"]==iso(at) else None
            return unpack(*row) if row else None
