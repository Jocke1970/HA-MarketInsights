"""Separate historical bars, never used for trading replay."""
import sqlite3
from contextlib import closing
from pathlib import Path
from .storage import utc_iso

class IndexStore:
    def __init__(self,directory):
        self.path=Path(directory)/"indices.sqlite3"
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS index_bars (symbol TEXT, bar_end TEXT, received TEXT, price TEXT, PRIMARY KEY(symbol,bar_end))")
    def append(self,results):
        rows=[(m["symbol"],at,utc_iso(q.received_at),price) for q,m in results.values() for at,price in m["chart_points"]]
        with closing(sqlite3.connect(self.path)) as db,db:
            before=db.total_changes
            db.executemany("INSERT OR IGNORE INTO index_bars VALUES (?,?,?,?)",rows)
            return db.total_changes-before
