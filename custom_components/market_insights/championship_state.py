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
from .championship_incremental import ReplayState,ordered_input,input_digest,ReceiptHash
from .championship_summary import empty_stats,accumulate,report_summary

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
        self._receipt_hashes={}
        self.last_receipt_mode="full"
        self.last_receipt_rows=0
        self.last_quote_count=0
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0,SCHEMA):
                raise RuntimeError("Unsupported incremental championship schema")
            db.execute("CREATE TABLE IF NOT EXISTS runs (season TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, rules TEXT NOT NULL, next_tick TEXT NOT NULL, receipt_count INTEGER NOT NULL, receipt_digest TEXT NOT NULL, state BLOB NOT NULL, state_digest TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS intervals (season TEXT NOT NULL, at TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(season,at))")
            db.execute("CREATE TABLE IF NOT EXISTS terminal (season TEXT PRIMARY KEY, receipt_digest TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS period_archive (season TEXT NOT NULL, kind TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(season,kind,start,end))")
            db.execute("CREATE TABLE IF NOT EXISTS result_projection (season TEXT NOT NULL, at TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL, evidence_digest TEXT NOT NULL, PRIMARY KEY(season,at))")
            db.execute("CREATE TABLE IF NOT EXISTS result_summary (season TEXT PRIMARY KEY, next_tick TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS receipt_cursor (season TEXT PRIMARY KEY, next_tick TEXT NOT NULL, token TEXT NOT NULL, count INTEGER NOT NULL, digest TEXT NOT NULL)")
            db.execute("PRAGMA user_version=1")

    def _load_summary(self,db,season,next_tick,full_audit):
        row=db.execute("SELECT next_tick,payload,digest FROM result_summary WHERE season=?",
                       (season.id,)).fetchone()
        stats=unpack(row[1],row[2]) if row else None
        if row and row[0]!=iso(next_tick):
            raise ValueError("Invalid result summary checkpoint")
        if full_audit or stats is None:
            rebuilt=empty_stats()
            expected=season.start.astimezone(timezone.utc)
            for at,payload,digest in db.execute(
                "SELECT at,payload,digest FROM result_projection WHERE season=? ORDER BY at",(season.id,)):
                event=unpack(payload,digest)
                if at!=iso(expected) or event["at"]!=at or expected>=next_tick:
                    raise ValueError("Invalid championship projection sequence")
                accumulate(rebuilt,event)
                expected+=STEP
            if expected!=next_tick:
                raise ValueError("Missing championship projections")
            if stats is not None and encode(stats)!=encode(rebuilt):
                raise ValueError("Corrupt championship result summary")
            stats=rebuilt
        count=(next_tick-season.start)//STEP
        if set(stats)!=set(empty_stats()) or any(r["points"]!=count for r in stats.values()):
            raise ValueError("Invalid summary point count")
        # Indexed metadata counts catch deleted/extra rows without decoding evidence.
        for table in ("intervals","result_projection"):
            n,first,last=db.execute("SELECT COUNT(*),MIN(at),MAX(at) FROM "+table+" WHERE season=?",
                                    (season.id,)).fetchone()
            if n!=count or (count and (first!=iso(season.start) or last!=iso(next_tick-STEP))):
                raise ValueError("Invalid championship interval count")
        return stats

    def _boundary_events(self,db,season,cutoff):
        needed={iso(season.start)}
        for kind in ("day","week","month","season"):
            w=period(season,kind,cutoff)
            if w:
                needed.add(iso(w.start))
        for kind,end in self._archive_periods(db,season,cutoff):
            w=period(season,kind,end-timedelta(microseconds=1))
            needed.update((iso(w.start),iso(end)))
        for at in sorted(needed-{iso(cutoff)}):
            row=db.execute("SELECT p.payload,p.digest,i.digest,p.evidence_digest FROM result_projection p "
                           "JOIN intervals i ON i.season=p.season AND i.at=p.at "
                           "WHERE p.season=? AND p.at=?",(season.id,at)).fetchone()
            if not row or row[2]!=row[3]:
                raise ValueError("Missing or corrupt period boundary")
            event=unpack(row[0],row[1])
            if event["at"]!=at:
                raise ValueError("Invalid period boundary")
            yield event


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
        self._audited.discard(season_id)
        self._receipt_hashes.pop(season_id,None)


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

    def _archive_periods(self,db,season,cutoff):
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
                yield kind,end
                cursor=end

    def _archive(self,db,season,report,cutoff):
        for kind,end in self._archive_periods(db,season,cutoff):
            table=completed_standings(season,report,kind,end)
            db.execute("INSERT INTO period_archive VALUES(?,?,?,?,?)",
                       (season.id,kind,table.start,table.end,encode(asdict(table))))


    def advance_from_store(self,season,store,cutoff):
        """Use receipt cursor with exact legacy digest; rebuild hash on restart."""
        return self.advance(season,None,cutoff,compact=True,summary=True,source=store)

    def advance(self,season,quotes,cutoff,*,compact=False,summary=False,source=None):
        """Advance using a complete point-in-time input prefix, never rewrite evidence.

        This first stage reads the prefix to verify its integrity; strategy
        calculations run only for new intervals. Any backdated insertion or
        changed receipt in a committed prefix fails closed.
        """
        if summary and not compact:
            raise ValueError("Summary requires compact projection")
        if season.official:
            raise ValueError("Official championship is not enabled")
        iso(cutoff)
        cutoff=cutoff.astimezone(timezone.utc)
        if cutoff<=season.start or cutoff>season.end or cutoff.minute%15 or cutoff.second or cutoff.microsecond:
            raise ValueError("Invalid championship cutoff")
        if source is not None and not summary:
            raise ValueError("Receipt cursor requires summary report")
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
                committed_digest=digest
            else:
                state=ReplayState(season)
                count=0
                previous=None
                committed_digest=ReceiptHash().digest()
                if db.execute("SELECT 1 FROM intervals WHERE season=? LIMIT 1",(season.id,)).fetchone():
                    raise ValueError("Orphan championship intervals")
            token=None
            mode="full"
            prefix_hash=ReceiptHash()
            if source is not None:
                saved=db.execute("SELECT next_tick,token,count,digest FROM receipt_cursor WHERE season=?",
                                 (season.id,)).fetchone()
                cached=self._receipt_hashes.get(season.id)
                # The persisted cursor is tied to the exact committed prefix.
                # Hashlib state is process-local; never trust a cursor on restart
                # until the reference prefix has been reconstructed.
                if saved and cached and season.id in self._audited:
                    expected=(iso(state.next_tick),count,committed_digest)
                    if (saved[0],saved[2],saved[3])!=expected:
                        raise ValueError("Invalid receipt cursor checkpoint")
                    if cached[0]==tuple(saved) and cached[1].count==count and cached[1].digest()==committed_digest:
                        token=json.loads(saved[1])
                quotes,new_token,mode=source.championship_receipts(
                    season.universe,season.start-STEP*500,cutoff,previous=previous,token=token)
                if mode=="delta":
                    prefix_hash=cached[1].copy()
                token=new_token
            ordered=ordered_input(quotes,season,cutoff)
            if mode=="full":
                prefix=[q for q in ordered if previous is not None and q.received_at<=previous]
                prefix_hash.extend(prefix)
                if count!=prefix_hash.count or committed_digest!=prefix_hash.digest():
                    raise ValueError("Committed receipt prefix changed")
                cursor=count
            else:
                if any(q.received_at<=previous for q in ordered):
                    raise ValueError("Receipt cursor returned committed quote")
                cursor=0
            full_audit=season.id not in self._audited or not compact
            if full_audit:
                self._audit_projection(db,season.id)
            aggregate=self._load_summary(db,season,state.next_tick,full_audit)
            while state.next_tick<cutoff:
                tick=state.next_tick
                begin=cursor
                while cursor<len(ordered) and ordered[cursor].received_at<=tick:
                    cursor+=1
                receipts=ordered[begin:cursor]
                prefix_hash.extend(receipts)
                event=state.step(receipts)
                payload,digest=pack(event)
                db.execute("INSERT INTO intervals VALUES(?,?,?,?)",(season.id,iso(tick),payload,digest))
                self._write_projection(db,season.id,event,digest)
                accumulate(aggregate,event)
            payload,digest=pack(state.dump())
            db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(season) DO UPDATE SET next_tick=excluded.next_tick,receipt_count=excluded.receipt_count,receipt_digest=excluded.receipt_digest,state=excluded.state,state_digest=excluded.state_digest",
                       (season.id,season.fingerprint,encode(season.rules()),iso(state.next_tick),prefix_hash.count,
                        prefix_hash.digest(),payload,digest))
            cursor_row=None
            if source is not None:
                cursor_row=(iso(state.next_tick),encode(token),prefix_hash.count,prefix_hash.digest())
                db.execute("INSERT INTO receipt_cursor VALUES(?,?,?,?,?) ON CONFLICT(season) DO UPDATE SET next_tick=excluded.next_tick,token=excluded.token,count=excluded.count,digest=excluded.digest",
                           (season.id,*cursor_row))
            else:
                db.execute("DELETE FROM receipt_cursor WHERE season=?",(season.id,))
            payload,digest=pack(aggregate)
            db.execute("INSERT INTO result_summary VALUES(?,?,?,?) ON CONFLICT(season) DO UPDATE SET next_tick=excluded.next_tick,payload=excluded.payload,digest=excluded.digest",
                       (season.id,iso(state.next_tick),payload,digest))
            # Verify contiguous exact interval keys before producing full reports.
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
            report_hash=prefix_hash.copy()
            report_hash.extend(final_receipts)
            report_digest=report_hash.digest()
            sealed=db.execute("SELECT receipt_digest,payload,digest FROM terminal WHERE season=?",
                              (season.id,)).fetchone()
            if sealed and (cutoff!=season.end or sealed[0]!=report_digest):
                raise ValueError("Sealed season receipt prefix changed")
            if cutoff==season.end:
                event=deepcopy(state).step(final_receipts,preview=True)
                payload,digest=pack(event)
                if sealed:
                    if unpack(sealed[1],sealed[2])!=unpack(payload,digest):
                        raise ValueError("Sealed season valuation changed")
                else:
                    db.execute("INSERT INTO terminal VALUES(?,?,?,?)",
                               (season.id,report_digest,payload,digest))
            if summary:
                report=report_summary(state,cutoff,report_digest,aggregate,
                                      self._boundary_events(db,season,cutoff),final_receipts)
            else:
                report=state.report(cutoff,ordered,steps(),final_receipts)
            self._archive(db,season,report,cutoff)
        self._audited.add(season.id)
        if cursor_row is not None:
            self._receipt_hashes[season.id]=(cursor_row,prefix_hash)
        else:
            self._receipt_hashes.pop(season.id,None)
        self.last_receipt_mode=mode
        self.last_receipt_rows=len(ordered)
        self.last_quote_count=report_hash.count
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
