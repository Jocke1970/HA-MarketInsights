"""Exact running result statistics and sparse period marks for runtime reports."""
from dataclasses import dataclass
from copy import deepcopy
from decimal import Decimal
from .analysis.signals import STRATEGIES
from .backtest import VERSION
from .championship_incremental import snapshot_from
from .portfolio import iso,value

ZERO=Decimal("0")

def empty_stats():
    return {s.id:{"points":0,"valid":0,"peak":None,"drawdown":"0",
                  "trades":0,"exits":0,"wins":0} for s in STRATEGIES}

def accumulate(stats,event):
    if set(event["snapshots"])!=set(stats):
        raise ValueError("Invalid snapshot field")
    for key,point in event["snapshots"].items():
        row=stats[key]
        row["points"]+=1
        equity=point["equity"]
        if equity is None:
            continue
        equity=Decimal(equity)
        row["valid"]+=1
        peak=max(Decimal(row["peak"]),equity) if row["peak"] is not None else equity
        row["peak"]=str(peak)
        if peak>0:
            row["drawdown"]=str(max(Decimal(row["drawdown"]),(1-equity/peak)*100))
    for trade in event["executions"]:
        execution=trade["execution"]
        if execution["status"]!="filled":
            continue
        row=stats[trade["strategy"]]
        row["trades"]+=1
        if execution["action"]=="sell":
            row["exits"]+=1
            row["wins"]+=Decimal(execution["realized_pnl"])>0

@dataclass(frozen=True)
class RuntimeResult:
    strategy: str
    strategy_version: str
    final: object
    snapshots: tuple
    trade_count: int
    max_drawdown_pct: Decimal | None
    valuation_coverage: Decimal
    win_rate_pct: Decimal | None
    pending_at_end: int
    expired: int

@dataclass(frozen=True)
class RuntimeReport:
    version: str
    start: str
    end: str
    universe: tuple
    input_digest: str
    policy: object
    results: tuple[RuntimeResult,...]

def report_summary(state,cutoff,digest,aggregate,events,preview_receipts):
    """Only boundary snapshots, never pretend this is a full equity curve."""
    clone=deepcopy(state)
    preview=clone.step(preview_receipts,preview=True)
    stats=deepcopy(aggregate)
    accumulate(stats,preview)
    points={s.id:[] for s in STRATEGIES}
    for event in [*events,preview]:
        for strategy,point in event["snapshots"].items():
            points[strategy].append(snapshot_from(point))
    result=[]
    for s in STRATEGIES:
        row=stats[s.id]
        result.append(RuntimeResult(s.id,s.version,
            value(clone.states[s.id],state.season.policy,clone.marks.values(),cutoff),
            tuple(points[s.id]),row["trades"],
            Decimal(row["drawdown"]) if row["points"]==row["valid"] else None,
            Decimal(row["valid"])/row["points"],
            Decimal(row["wins"])*100/row["exits"] if row["exits"] else None,
            sum(k[0]==s.id for k in clone.pending),clone.expired[s.id]))
    return RuntimeReport(VERSION,iso(state.season.start),iso(cutoff),
                         state.season.universe,digest,state.season.policy,tuple(result))
