"""Version-locked season registry and immutable completed standings."""
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
import json
import sqlite3

def encode(value):
    return json.dumps(value,default=str,sort_keys=True,separators=(",",":"),allow_nan=False)

class ChampionshipStore:
    def __init__(self,directory):
        directory=Path(directory)
        directory.mkdir(parents=True,exist_ok=True)
        self.path=directory/"championship.sqlite3"
        with closing(sqlite3.connect(self.path)) as db,db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0,1):
                raise RuntimeError("Unsupported championship schema")
            db.execute("CREATE TABLE IF NOT EXISTS seasons (id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, rules TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS standings (season TEXT NOT NULL, kind TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(season,kind,start,end))")
            db.execute("PRAGMA user_version=1")
    def register(self,season):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT fingerprint FROM seasons WHERE id=?",(season.id,)).fetchone()
            if row:
                if row[0]!=season.fingerprint:
                    raise ValueError("Season rules are locked")
                return False
            db.execute("INSERT INTO seasons VALUES (?,?,?)",(season.id,season.fingerprint,encode(season.rules())))
            return True
    def archive(self,season,table):
        from .portfolio import iso
        from datetime import datetime
        if not table.complete or not table.comparable or table.as_of!=table.end:
            raise ValueError("Only complete comparable results can be archived")
        if not iso(season.start)<=table.start<table.end<=iso(season.end):
            raise ValueError("Result outside season")
        from .championship import period
        w=period(season,table.kind,datetime.fromisoformat(table.end)-__import__("datetime").timedelta(microseconds=1))
        if (table.start,table.end)!=(iso(w.start),iso(w.end)):
            raise ValueError("Invalid calendar period")
        from .analysis.signals import STRATEGIES
        if len(table.standings)!=len(STRATEGIES) or {r.strategy for r in table.standings}!={s.id for s in STRATEGIES}:
            raise ValueError("Invalid strategy field")
        self.register(season)
        key=(season.id,table.kind,table.start,table.end)
        payload=encode(asdict(table))
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT payload FROM standings WHERE season=? AND kind=? AND start=? AND end=?",key).fetchone()
            if row:
                if row[0]!=payload:
                    raise ValueError("Archived results are immutable")
                return False
            db.execute("INSERT INTO standings VALUES (?,?,?,?,?)",key+(payload,))
            return True
    def history(self,season_id):
        with closing(sqlite3.connect(self.path)) as db:
            return [json.loads(r[0]) for r in db.execute("SELECT payload FROM standings WHERE season=? ORDER BY end,kind",(season_id,))]
