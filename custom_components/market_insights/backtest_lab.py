"""Bounded manual laboratory, independent from Championship."""
import json
import re
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
from .backtest import replay, save_result
from .portfolio import Policy
from .preseason import plain

MAX_WINDOW = timedelta(days=7)
WARMUP = timedelta(minutes=7500)

def validate(body, enabled, now):
    if not isinstance(body, dict):
        raise ValueError("Invalid request")
    start, end = (datetime.fromisoformat(body[k]) for k in ("start", "end"))
    if any(t.utcoffset() is None for t in (start, end)):
        raise ValueError("Timezone required")
    start, end = (t.astimezone(timezone.utc) for t in (start, end))
    if any(t.minute % 15 or t.second or t.microsecond for t in (start, end)):
        raise ValueError("Quarter-hour boundaries required")
    if not start < end <= now or end-start > MAX_WINDOW:
        raise ValueError("Invalid replay window")
    coins = body["coins"]
    if not isinstance(coins,list) or not coins or any(not isinstance(c,str) or c not in enabled for c in coins) or len(set(coins)) != len(coins):
        raise ValueError("Invalid universe")
    raw = body.get("policy",{})
    if not isinstance(raw,dict) or set(raw)-{"initial_cash","allocation_pct","fee_bps","spread_bps"}:
        raise ValueError("Invalid policy")
    policy = Policy(**{k:Decimal(str(v)) for k,v in raw.items()})
    return start,end,tuple(sorted((f"crypto:{c}","coingecko") for c in coins)),policy

def run(store,start,end,universe,policy):
    quotes=[]
    coverage={}
    for instrument,source in universe:
        history=store.history_as_of(instrument,"SEK",source,start-WARMUP,end)
        count=sum(start<=q.received_at<end and start<=q.observed_at<end for q in history)
        if not count:
            raise ValueError("No recorded quotes in window")
        coverage[instrument]=count
        quotes.extend(history)
    report=replay(quotes,start,end,universe,policy)
    run_id=uuid4().hex
    save_result(report,store.path.parent,run_id)
    return {"id":run_id,"report":plain(asdict(report)),"recorded_quotes":coverage}

def load_report(directory,run_id):
    if not re.fullmatch(r"[a-f0-9]{32}",run_id):
        raise ValueError("Invalid ID")
    path=Path(directory)/"backtests"/(run_id+".json")
    return {"id":run_id,"report":json.loads(path.read_text(encoding="utf-8"))}

def list_reports(directory):
    folder=Path(directory)/"backtests"
    paths=[p for p in folder.glob("*.json") if re.fullmatch(r"[a-f0-9]{32}",p.stem)]
    paths.sort(key=lambda p:p.stat().st_mtime,reverse=True)
    return {"reports":[{"id":p.stem,"saved_at":datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat()} for p in paths[:50]]}
