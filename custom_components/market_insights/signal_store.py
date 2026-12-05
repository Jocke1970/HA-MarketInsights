"""Append-only signal ledger, separate from the live quote database."""
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
import json
import sqlite3

class SignalStore:
    def __init__(self,directory):
        directory=Path(directory)
        directory.mkdir(parents=True,exist_ok=True)
        self.path=directory/"signals.sqlite3"
        with closing(sqlite3.connect(self.path)) as db,db:
            version=db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0,1):
                raise RuntimeError("Unsupported signal schema")
            db.execute("""CREATE TABLE IF NOT EXISTS signals (
                run_id TEXT NOT NULL, strategy TEXT NOT NULL, strategy_version TEXT NOT NULL,
                instrument TEXT NOT NULL, currency TEXT NOT NULL, source TEXT NOT NULL,
                bucket_end TEXT NOT NULL, decision_at TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(run_id,strategy,strategy_version,instrument,currency,source,bucket_end)
            )""")
            db.execute("PRAGMA user_version=1")

    def append(self,run_id,signals):
        if not isinstance(run_id,str) or not run_id.strip():
            raise ValueError("Explicit run ID required")
        rows=[(run_id,s.strategy,s.strategy_version,s.instrument,s.currency,s.source,s.bucket_end,
               s.decision_at,json.dumps(asdict(s),sort_keys=True,allow_nan=False)) for s in signals]
        with closing(sqlite3.connect(self.path)) as db,db:
            before=db.total_changes
            db.executemany("INSERT INTO signals VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",rows)
            return db.total_changes-before

    def history(self,run_id,instrument=None):
        with closing(sqlite3.connect(self.path)) as db:
            if instrument is None:
                rows=db.execute("SELECT payload FROM signals WHERE run_id=? ORDER BY decision_at,strategy,instrument",(run_id,))
            else:
                rows=db.execute("SELECT payload FROM signals WHERE run_id=? AND instrument=? ORDER BY decision_at,strategy",(run_id,instrument))
            return [json.loads(row[0]) for row in rows]
