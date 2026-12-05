"""Deterministic event-time replay of simulation strategies, isolated from live state."""
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from .analysis.signals import evaluate, STRATEGIES, Action
from .portfolio import Policy, initial, execute, value, iso

VERSION = "1.0.0"
STEP = timedelta(minutes=15)
TTL = timedelta(minutes=30)
ZERO = Decimal("0")

@dataclass(frozen=True)
class Snapshot:
    at: str
    equity: Decimal | None
    cash: Decimal
    missing: tuple[str,...]

@dataclass(frozen=True)
class Trade:
    strategy: str
    decision_at: str
    signal_digest: str
    observed_at: str
    received_at: str
    execution: object

@dataclass(frozen=True)
class Result:
    strategy: str
    strategy_version: str
    final: object
    snapshots: tuple[Snapshot,...]
    trades: tuple[Trade,...]
    max_drawdown_pct: Decimal | None
    valuation_coverage: Decimal
    win_rate_pct: Decimal | None
    pending_at_end: int
    expired: int

@dataclass(frozen=True)
class Backtest:
    version: str
    start: str
    end: str
    universe: tuple[tuple[str,str],...]
    input_digest: str
    policy: Policy
    results: tuple[Result,...]

def _stats(points,trades):
    peak=None
    drawdown=ZERO
    valid=0
    for point in points:
        if point.equity is None:
            continue
        valid+=1
        peak=point.equity if peak is None else max(peak,point.equity)
        if peak>0:
            drawdown=max(drawdown,(1-point.equity/peak)*100)
    exits=[t.execution for t in trades if t.execution.action=="sell"]
    wins=sum(t.realized_pnl>0 for t in exits)
    return (drawdown if valid==len(points) else None,
            Decimal(valid)/len(points),
            Decimal(wins)*100/len(exits) if exits else None)

def replay(quotes, start, end, universe, policy=None):
    """Replay [start,end), mark at end, no trades at or after end.

    Universe is explicit (instrument, source), one source per instrument.
    Decisions at UTC quarter hours use only received quotes and completed bars.
    Receipts at the same instant are processed before new decisions; exits
    precede entries within a receipt batch. First outstanding intent wins
    until executed, rejected, or expired. No fills at the decision quote.
    """
    policy=policy or Policy()
    for t in (start,end):
        iso(t)
        if t.second or t.microsecond or t.minute%15:
            raise ValueError("Quarter-hour aligned boundaries required")
    start,end=start.astimezone(timezone.utc),end.astimezone(timezone.utc)
    if start>=end:
        raise ValueError("Invalid replay window")
    universe=tuple(sorted(universe))
    if not universe or len({i for i,s in universe})!=len(universe) or any(not i.startswith("crypto:") or not s for i,s in universe):
        raise ValueError("Explicit unique SEK crypto universe required")
    keys=set(universe)
    # Ignore out-of-universe or post-window input, reject conflicting duplicates.
    dedup={}
    earliest=start-STEP*500
    for q in quotes:
        if q.currency!="SEK" or (q.instrument_id,q.source) not in keys or q.received_at>end or q.observed_at<earliest:
            continue
        key=(q.instrument_id,q.source,q.observed_at)
        if key in dedup and dedup[key]!=q:
            raise ValueError("Conflicting duplicate quote")
        dedup[key]=q
    ordered=sorted(dedup.values(),key=lambda q:(q.received_at,q.instrument_id,q.source,q.observed_at))
    digest=sha256(json.dumps([[q.instrument_id,q.source,iso(q.observed_at),iso(q.received_at),str(q.price)] for q in ordered],separators=(",",":")).encode()).hexdigest()
    histories={key:[] for key in universe}
    marks={}
    states={s.id:initial(policy) for s in STRATEGIES}
    points={s.id:[] for s in STRATEGIES}
    trades={s.id:[] for s in STRATEGIES}
    expired={s.id:0 for s in STRATEGIES}
    pending={}
    cursor=0
    tick=start

    def expire(at):
        for key,s in list(pending.items()):
            if at-datetime.fromisoformat(s.decision_at)>TTL:
                expired[s.strategy]+=1
                del pending[key]

    def receive(at, batch, allow_fill):
        expire(at)
        candidates={}
        for q in batch:
            k=(q.instrument_id,q.source)
            histories[k].append(q)
            old=marks.get(k)
            if old is None or (q.observed_at,q.received_at)>(old.observed_at,old.received_at):
                marks[k]=q
            if allow_fill:
                for s in STRATEGIES:
                    pk=(s.id,k)
                    intent=pending.get(pk)
                    if intent and q.observed_at>datetime.fromisoformat(intent.decision_at) and q.is_fresh(at,TTL):
                        candidates.setdefault(pk,q)
        for pk,q in sorted(candidates.items(),key=lambda item:(pending[item[0]].action!=Action.SELL,item[0])):
            intent=pending.pop(pk)
            states[intent.strategy],event=execute(states[intent.strategy],policy,intent,q,at)
            if event.status=="filled":
                trades[intent.strategy].append(Trade(intent.strategy,intent.decision_at,intent.input_digest,iso(q.observed_at),iso(q.received_at),event))

    def snapshot(at):
        for s in STRATEGIES:
            v=value(states[s.id],policy,marks.values(),at)
            points[s.id].append(Snapshot(iso(at),v.equity,v.cash,v.missing))

    while tick<=end:
        while cursor<len(ordered) and ordered[cursor].received_at<=tick:
            at=ordered[cursor].received_at
            batch=[]
            while cursor<len(ordered) and ordered[cursor].received_at==at:
                batch.append(ordered[cursor])
                cursor+=1
            receive(at,batch,start<=at<end)
        expire(tick)
        snapshot(tick)
        if tick==end:
            break
        for instrument,source in universe:
            k=(instrument,source)
            histories[k]=[q for q in histories[k] if q.observed_at>=tick-STEP*500]
            for signal in evaluate(histories[k],instrument,"SEK",source,tick):
                pk=(signal.strategy,k)
                if signal.action in (Action.BUY,Action.SELL) and pk not in pending:
                    pending[pk]=signal
        tick+=STEP

    results=[]
    for s in STRATEGIES:
        dd,coverage,win=_stats(points[s.id],trades[s.id])
        results.append(Result(s.id,s.version,value(states[s.id],policy,marks.values(),end),
                              tuple(points[s.id]),tuple(trades[s.id]),dd,coverage,win,
                              sum(k[0]==s.id for k in pending),expired[s.id]))
    return Backtest(VERSION,iso(start),iso(end),universe,digest,policy,tuple(results))

def save_result(result,directory,run_id):
    """Create one immutable-by-API JSON report, never overwrite a run."""
    from pathlib import Path
    import re
    if not isinstance(run_id,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",run_id):
        raise ValueError("Invalid run ID")
    directory=Path(directory)/"backtests"
    directory.mkdir(parents=True,exist_ok=True)
    path=directory/(run_id+".json")
    payload=json.dumps(asdict(result),default=str,sort_keys=True,allow_nan=False)
    with path.open("x",encoding="utf-8") as f:
        f.write(payload+"\n")
    return path
