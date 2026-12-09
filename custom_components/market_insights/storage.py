"""SQLite quote history; synchronous operations belong in an executor."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from .models import Quote
from pathlib import Path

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
            db.execute("PRAGMA user_version=1")

    def append(self, quotes):
        rows = [(q.instrument_id, q.currency, q.source, utc_iso(q.observed_at), utc_iso(q.received_at), str(q.price)) for q in quotes]
        with closing(sqlite3.connect(self.path)) as db, db:
            before = db.total_changes
            db.executemany("INSERT INTO quotes VALUES (?,?,?,?,?,?) ON CONFLICT(instrument,currency,source,observed) DO NOTHING", rows)
            return db.total_changes - before

    def append_with_outcomes(self, quotes):
        """Same insert-only transaction, with exact per-observation write evidence."""
        outcomes=[]
        with closing(sqlite3.connect(self.path)) as db, db:
            before=db.total_changes
            for q in quotes:
                observed,received=utc_iso(q.observed_at),utc_iso(q.received_at)
                cursor=db.execute("INSERT INTO quotes VALUES (?,?,?,?,?,?) ON CONFLICT(instrument,currency,source,observed) DO NOTHING",
                                  (q.instrument_id,q.currency,q.source,observed,received,str(q.price)))
                outcomes.append({"instrument":q.instrument_id,"observed_at":observed,
                                 "received_at":received,"write":"inserted" if cursor.rowcount else "duplicate"})
            inserted=db.total_changes-before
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
