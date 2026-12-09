"""SQLite quote history; synchronous operations belong in an executor."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from .models import Quote
from pathlib import Path
from uuid import uuid4

def utc_iso(value):
    if value.utcoffset() is None:
        raise ValueError("Timezone-aware timestamp required")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

class QuoteStore:
    def __init__(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "market.sqlite3"
        with closing(sqlite3.connect(self.path)) as db, db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise RuntimeError("Unsupported database schema")
            db.execute("CREATE TABLE IF NOT EXISTS quotes (instrument TEXT NOT NULL, currency TEXT NOT NULL, source TEXT NOT NULL, observed TEXT NOT NULL, received TEXT NOT NULL, price TEXT NOT NULL, PRIMARY KEY (instrument, currency, source, observed))")
            db.execute("CREATE INDEX IF NOT EXISTS quotes_receipt ON quotes(instrument,currency,source,received,observed)")
            db.execute("CREATE TABLE IF NOT EXISTS receipt_meta (id INTEGER PRIMARY KEY CHECK(id=1), ledger TEXT NOT NULL, mutation INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO receipt_meta VALUES(1,?,0)",(uuid4().hex,))
            db.execute("CREATE TABLE IF NOT EXISTS receipt_changes (seq INTEGER PRIMARY KEY AUTOINCREMENT, instrument TEXT NOT NULL, currency TEXT NOT NULL, source TEXT NOT NULL, observed TEXT NOT NULL, received TEXT NOT NULL)")
            db.execute("""CREATE TRIGGER IF NOT EXISTS receipt_insert AFTER INSERT ON quotes BEGIN
                INSERT INTO receipt_changes(instrument,currency,source,observed,received)
                VALUES(NEW.instrument,NEW.currency,NEW.source,NEW.observed,NEW.received); END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS receipt_update AFTER UPDATE ON quotes BEGIN
                UPDATE receipt_meta SET mutation=mutation+1 WHERE id=1; END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS receipt_delete AFTER DELETE ON quotes BEGIN
                UPDATE receipt_meta SET mutation=mutation+1 WHERE id=1; END""")
            # REPLACE can delete an existing row without invoking a DELETE
            # trigger (recursive_triggers may be off). Detect it explicitly.
            db.execute("CREATE TABLE IF NOT EXISTS receipt_insert_guard (id INTEGER PRIMARY KEY CHECK(id=1), replaced INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO receipt_insert_guard VALUES(1,0)")
            db.execute("""CREATE TRIGGER IF NOT EXISTS receipt_before_insert BEFORE INSERT ON quotes BEGIN
                UPDATE receipt_insert_guard SET replaced=EXISTS(SELECT 1 FROM quotes WHERE
                    instrument=NEW.instrument AND currency=NEW.currency AND source=NEW.source AND observed=NEW.observed) WHERE id=1; END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS receipt_replace AFTER INSERT ON quotes BEGIN
                UPDATE receipt_meta SET mutation=mutation+(SELECT replaced FROM receipt_insert_guard WHERE id=1) WHERE id=1;
                UPDATE receipt_insert_guard SET replaced=0 WHERE id=1; END""")
            db.execute("PRAGMA user_version=1")

    def append(self, quotes):
        rows = [(q.instrument_id, q.currency, q.source, utc_iso(q.observed_at), utc_iso(q.received_at), str(q.price)) for q in quotes]
        with closing(sqlite3.connect(self.path)) as db, db:
            cursor=db.executemany("INSERT INTO quotes VALUES (?,?,?,?,?,?) ON CONFLICT(instrument,currency,source,observed) DO NOTHING", rows)
            return cursor.rowcount

    def append_with_outcomes(self, quotes):
        """Same insert-only transaction, with exact per-observation write evidence."""
        outcomes=[]
        with closing(sqlite3.connect(self.path)) as db, db:
            inserted=0
            for q in quotes:
                observed,received=utc_iso(q.observed_at),utc_iso(q.received_at)
                cursor=db.execute("INSERT INTO quotes VALUES (?,?,?,?,?,?) ON CONFLICT(instrument,currency,source,observed) DO NOTHING",
                                  (q.instrument_id,q.currency,q.source,observed,received,str(q.price)))
                outcomes.append({"instrument":q.instrument_id,"observed_at":observed,
                                 "received_at":received,"write":"inserted" if cursor.rowcount else "duplicate"})
                inserted+=cursor.rowcount
        return inserted,outcomes

    def history(self, instrument, currency, source, start, end):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT observed, received, price FROM quotes WHERE instrument=? AND currency=? AND source=? AND observed>=? AND observed<? ORDER BY observed", (instrument,currency,source,utc_iso(start),utc_iso(end))).fetchall()

    def history_as_of(self, instrument, currency, source, start, as_of):
        """Return observations already known at the decision timestamp."""
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT observed, received, price FROM quotes WHERE instrument=? AND currency=? AND source=? AND observed>=? AND observed<? AND received<=? ORDER BY observed", (instrument,currency,source,utc_iso(start),utc_iso(as_of),utc_iso(as_of))).fetchall()
        return [Quote(instrument,currency,Decimal(price),datetime.fromisoformat(observed),datetime.fromisoformat(received),source) for observed,received,price in rows]

    def championship_input(self,universe,start,cutoff):
        """One consistent read snapshot for the full input-prefix audit."""
        quotes=[]
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN")
            for instrument,source in universe:
                rows=db.execute("SELECT observed,received,price FROM quotes WHERE instrument=? AND currency='SEK' AND source=? AND observed>=? AND observed<? AND received<=? ORDER BY observed",
                                (instrument,source,utc_iso(start),utc_iso(cutoff),utc_iso(cutoff)))
                quotes.extend(Quote(instrument,"SEK",Decimal(price),datetime.fromisoformat(observed),
                                    datetime.fromisoformat(received),source) for observed,received,price in rows)
        return quotes

    def championship_receipts(self,universe,start,cutoff,*,previous=None,token=None):
        """Read a consistent ledger snapshot; audit on unknown lineage or prior mutations.

        Only the insert journal after the token and the received-time suffix
        are visited on normal polls. The journal tracks all inserts, including
        late arrivals, and does not change original quote identities.
        """
        start,cutoff=utc_iso(start),utc_iso(cutoff)
        previous=utc_iso(previous) if previous is not None else None
        quotes=[]
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN")
            ledger,mutation=db.execute("SELECT ledger,mutation FROM receipt_meta WHERE id=1").fetchone()
            seq=db.execute("SELECT COALESCE(MAX(seq),0) FROM receipt_changes").fetchone()[0]
            current={"ledger":ledger,"mutation":mutation,"seq":seq}
            delta=(previous is not None and isinstance(token,dict)
                   and token.get("ledger")==ledger and token.get("mutation")==mutation
                   and type(token.get("seq")) is int and 0<=token["seq"]<=seq)
            if delta:
                # The journal is append-only under supported access; a gap
                # indicates deletion or replacement and forces a complete audit.
                count=db.execute("SELECT COUNT(*) FROM receipt_changes WHERE seq>?",
                                 (token["seq"],)).fetchone()[0]
                # SQLite AUTOINCREMENT gaps can legitimately occur; the trigger
                # inserts exactly once for each successful quote insert.
                if count!=seq-token["seq"]:
                    delta=False
                elif db.execute("SELECT 1 FROM receipt_changes WHERE seq>? AND currency='SEK' AND received<=? AND observed>=? LIMIT 1",
                                (token["seq"],previous,start)).fetchone():
                    # Conservative: unrelated historical SEK inserts also force audit.
                    delta=False
            for instrument,source in universe:
                sql="SELECT observed,received,price FROM quotes WHERE instrument=? AND currency='SEK' AND source=? AND observed>=? AND observed<? AND received<=?"
                params=(instrument,source,start,cutoff,cutoff)
                if delta:
                    sql+=" AND received>?"
                    params+=(previous,)
                for observed,received,price in db.execute(sql,params):
                    quotes.append(Quote(instrument,"SEK",Decimal(price),datetime.fromisoformat(observed),
                                        datetime.fromisoformat(received),source))
        return quotes,current,"delta" if delta else "full"
