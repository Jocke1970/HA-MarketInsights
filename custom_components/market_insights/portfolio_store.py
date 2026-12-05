"""Transactional simulation state and execution ledger with idempotent signal keys."""
from contextlib import closing
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
import json
import sqlite3
from .portfolio import Portfolio,Position,Policy,initial,execute,iso,VERSION

def encode(obj):
    return json.dumps(asdict(obj),sort_keys=True,default=str,allow_nan=False)

def decode(payload):
    d=json.loads(payload)
    return Portfolio(Decimal(d["cash"]),tuple(Position(p["instrument"],p["source"],Decimal(p["quantity"]),Decimal(p["cost_basis"])) for p in d["positions"]),
                     Decimal(d["realized_pnl"]),Decimal(d["fees_paid"]),d["last_execution_at"])

class PortfolioStore:
    def __init__(self,directory):
        directory=Path(directory)
        directory.mkdir(parents=True,exist_ok=True)
        self.path=directory/"portfolios.sqlite3"
        with closing(sqlite3.connect(self.path)) as db,db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0,1):
                raise RuntimeError("Unsupported portfolio schema")
            db.execute("CREATE TABLE IF NOT EXISTS portfolios (run_id TEXT, strategy TEXT, version TEXT, policy TEXT NOT NULL, state TEXT NOT NULL, PRIMARY KEY(run_id,strategy,version))")
            db.execute("CREATE TABLE IF NOT EXISTS executions (run_id TEXT, strategy TEXT, version TEXT, instrument TEXT, currency TEXT, source TEXT, bucket_end TEXT, payload TEXT NOT NULL, PRIMARY KEY(run_id,strategy,version,instrument,currency,source,bucket_end))")
            db.execute("PRAGMA user_version=1")

    def apply(self,run_id,policy,signal,quote,as_of):
        if not isinstance(run_id,str) or not run_id.strip():
            raise ValueError("Explicit run ID required")
        key=(run_id,signal.strategy,signal.strategy_version)
        signal_key=key+(signal.instrument,signal.currency,signal.source,signal.bucket_end)
        policy_json=json.dumps({"engine_version":VERSION,"policy":json.loads(encode(policy))},sort_keys=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT policy,state FROM portfolios WHERE run_id=? AND strategy=? AND version=?",key).fetchone()
            if row and row[0]!=policy_json:
                raise ValueError("Portfolio policy is immutable within a run")
            state=decode(row[1]) if row else initial(policy)
            prior=db.execute("SELECT payload FROM executions WHERE run_id=? AND strategy=? AND version=? AND instrument=? AND currency=? AND source=? AND bucket_end=?",signal_key).fetchone()
            if prior:
                return state,json.loads(prior[0]),False
            updated,event=execute(state,policy,signal,quote,as_of)
            payload=json.loads(encode(event))
            payload.update({"signal_digest":signal.input_digest,"decision_at":signal.decision_at,
                            "quote_observed_at":iso(quote.observed_at) if quote else None,
                            "quote_received_at":iso(quote.received_at) if quote else None})
            # A missing future quote is not yet a terminal decision; retry until expiry.
            if event.reason in ("missing_matching_quote","quote_not_eligible"):
                return state,payload,False
            db.execute("INSERT INTO portfolios VALUES (?,?,?,?,?) ON CONFLICT(run_id,strategy,version) DO UPDATE SET state=excluded.state",key+(policy_json,encode(updated)))
            db.execute("INSERT INTO executions VALUES (?,?,?,?,?,?,?,?)",signal_key+(json.dumps(payload,sort_keys=True),))
            return updated,payload,True

    def load(self,run_id,strategy,version):
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT state FROM portfolios WHERE run_id=? AND strategy=? AND version=?",(run_id,strategy,version)).fetchone()
            return decode(row[0]) if row else None

    def history(self,run_id,strategy,version):
        with closing(sqlite3.connect(self.path)) as db:
            rows=db.execute("SELECT payload FROM executions WHERE run_id=? AND strategy=? AND version=? ORDER BY bucket_end,instrument,source",(run_id,strategy,version))
            return [json.loads(r[0]) for r in rows]
