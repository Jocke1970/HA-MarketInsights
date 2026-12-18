"""Insert-only chart currency cache; entirely separate from the decision ledger."""
from contextlib import closing
from pathlib import Path
import sqlite3

from .storage import utc_iso


class ChartCurrencyStore:
    def __init__(self, directory):
        self.path = Path(directory) / "chart_currency.sqlite3"
        with closing(sqlite3.connect(self.path)) as db, db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
                raise ValueError("Unsupported chart currency schema")
            db.execute("CREATE TABLE IF NOT EXISTS quotes (instrument TEXT NOT NULL, currency TEXT NOT NULL, source TEXT NOT NULL, observed TEXT NOT NULL, received TEXT NOT NULL, price TEXT NOT NULL, PRIMARY KEY (instrument,currency,source,observed))")
            db.execute("PRAGMA user_version=1")

    def append(self, quotes):
        """Keep actual USD quotes only when the matching SEK receipt exists in the batch."""
        def key(q):
            return q.instrument_id, q.source, q.observed_at, q.received_at
        primary = {key(q) for q in quotes if q.currency == "SEK"}
        rows = [(q.instrument_id, q.currency, q.source, utc_iso(q.observed_at),
                 utc_iso(q.received_at), str(q.price)) for q in quotes
                if q.currency == "USD" and q.source == "coingecko"
                and q.instrument_id.startswith("crypto:") and key(q) in primary]
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.executemany("INSERT OR IGNORE INTO quotes VALUES (?,?,?,?,?,?)", rows).rowcount
