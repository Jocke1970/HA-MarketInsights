"""Incremental replay state machine; reference oracle remains backtest.replay."""
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime,timezone
from decimal import Decimal
from hashlib import sha256
from itertools import groupby
import json
from .analysis.signals import Action,Signal,STRATEGIES,evaluate
from .backtest import Backtest,Result,Snapshot,Trade,STEP,TTL,VERSION,_stats
from .models import Quote
from .portfolio import Portfolio,Position,Execution,initial,execute,value,iso

def quote_row(q):
    return [q.instrument_id,q.source,iso(q.observed_at),iso(q.received_at),str(q.price)]

def quote_from(row):
    instrument,source,observed,received,price=row
    return Quote(instrument,"SEK",Decimal(price),datetime.fromisoformat(observed),
                 datetime.fromisoformat(received),source)

def ordered_input(quotes,season,end):
    keys=set(season.universe)
    dedup={}
    earliest=season.start-STEP*500
    for q in quotes:
        if q.currency!="SEK" or (q.instrument_id,q.source) not in keys or q.received_at>end or q.observed_at<earliest:
            continue
        key=(q.instrument_id,q.source,q.observed_at)
        if key in dedup and dedup[key]!=q:
            raise ValueError("Conflicting duplicate quote")
        dedup[key]=q
    return sorted(dedup.values(),key=lambda q:(q.received_at,q.instrument_id,q.source,q.observed_at))

class ReceiptHash:
    """Streaming form of the reference canonical JSON-array SHA-256."""
    def __init__(self):
        self.hash=sha256(b"[")
        self.count=0

    def copy(self):
        other=ReceiptHash()
        other.hash=self.hash.copy()
        other.count=self.count
        return other

    def extend(self,quotes):
        for q in quotes:
            if self.count:
                self.hash.update(b",")
            self.hash.update(json.dumps(quote_row(q),separators=(",",":")).encode())
            self.count+=1

    def digest(self):
        h=self.hash.copy()
        h.update(b"]")
        return h.hexdigest()

def input_digest(quotes):
    return sha256(json.dumps([quote_row(q) for q in quotes],separators=(",",":")).encode()).hexdigest()

def signal_from(data):
    return Signal(**{**data,"action":Action(data["action"])})

def portfolio_from(data):
    return Portfolio(Decimal(data["cash"]),tuple(Position(p["instrument"],p["source"],
                     Decimal(p["quantity"]),Decimal(p["cost_basis"])) for p in data["positions"]),
                     Decimal(data["realized_pnl"]),Decimal(data["fees_paid"]),data["last_execution_at"])

def snapshot_from(data):
    return Snapshot(data["at"],Decimal(data["equity"]) if data["equity"] is not None else None,
                    Decimal(data["cash"]),tuple(data["missing"]))

def trade_from(data):
    event=dict(data["execution"])
    for k in ("quantity","reference_price","execution_price","gross","fee","cash_delta","realized_pnl"):
        event[k]=Decimal(event[k]) if event[k] is not None else None
    return Trade(data["strategy"],data["decision_at"],data["signal_digest"],data["observed_at"],
                 data["received_at"],Execution(**event))

class ReplayState:
    """Checkpoint is AFTER a decision tick; its next tick is not yet committed."""
    def __init__(self,season):
        self.season=season
        self.next_tick=season.start.astimezone(timezone.utc)
        self.histories={k:[] for k in season.universe}
        self.marks={}
        self.states={s.id:initial(season.policy) for s in STRATEGIES}
        self.pending={}
        self.expired={s.id:0 for s in STRATEGIES}

    def dump(self):
        return {"next_tick":iso(self.next_tick),
                "histories":[[list(k),[quote_row(q) for q in v]] for k,v in sorted(self.histories.items())],
                "marks":[quote_row(q) for k,q in sorted(self.marks.items())],
                "states":{k:asdict(v) for k,v in self.states.items()},
                "pending":[asdict(s) for k,s in sorted(self.pending.items())],
                "expired":dict(self.expired)}

    @classmethod
    def load(cls,season,data):
        state=cls(season)
        state.next_tick=datetime.fromisoformat(data["next_tick"])
        state.histories={tuple(k):[quote_from(q) for q in v] for k,v in data["histories"]}
        for row in data["marks"]:
            q=quote_from(row)
            state.marks[(q.instrument_id,q.source)]=q
        state.states={k:portfolio_from(v) for k,v in data["states"].items()}
        state.pending={}
        for row in data["pending"]:
            s=signal_from(row)
            state.pending[(s.strategy,(s.instrument,s.source))]=s
        state.expired=dict(data["expired"])
        if (set(state.histories)!=set(season.universe) or set(state.marks)-set(season.universe)
            or set(state.states)!={s.id for s in STRATEGIES} or set(state.expired)!=set(state.states)
            or state.next_tick<season.start or state.next_tick>season.end
            or any(k[0] not in state.states or k[1] not in state.histories for k in state.pending)):
            raise ValueError("Invalid checkpoint")
        return state

    def _expire(self,at):
        for key,s in list(self.pending.items()):
            if at-datetime.fromisoformat(s.decision_at)>TTL:
                self.expired[s.strategy]+=1
                del self.pending[key]

    def _receive(self,at,batch,allow_fill,executions):
        self._expire(at)
        candidates={}
        for q in batch:
            k=(q.instrument_id,q.source)
            self.histories[k].append(q)
            old=self.marks.get(k)
            if old is None or (q.observed_at,q.received_at)>(old.observed_at,old.received_at):
                self.marks[k]=q
            if allow_fill:
                for s in STRATEGIES:
                    pk=(s.id,k)
                    intent=self.pending.get(pk)
                    if intent and q.observed_at>datetime.fromisoformat(intent.decision_at) and q.is_fresh(at,TTL):
                        candidates.setdefault(pk,q)
        for pk,q in sorted(candidates.items(),key=lambda item:(self.pending[item[0]].action!=Action.SELL,item[0])):
            intent=self.pending.pop(pk)
            self.states[intent.strategy],event=execute(self.states[intent.strategy],self.season.policy,intent,q,at)
            executions.append(Trade(intent.strategy,intent.decision_at,intent.input_digest,
                                    iso(q.observed_at),iso(q.received_at),event))

    def _mark(self,at):
        points={}
        for s in STRATEGIES:
            v=value(self.states[s.id],self.season.policy,self.marks.values(),at)
            points[s.id]=Snapshot(iso(at),v.equity,v.cash,v.missing)
        return points

    def step(self,receipts,*,preview=False):
        at=self.next_tick
        if at>self.season.end or (at==self.season.end and not preview):
            raise ValueError("Tick outside season")
        executions=[]
        for received,batch in groupby(receipts,key=lambda q:q.received_at):
            if received>at:
                raise ValueError("Receipt beyond tick")
            self._receive(received,list(batch),self.season.start<=received and
                          (not preview or received<at),executions)
        self._expire(at)
        points=self._mark(at)
        decisions=[]
        if not preview:
            for instrument,source in self.season.universe:
                k=(instrument,source)
                self.histories[k]=[q for q in self.histories[k] if q.observed_at>=at-STEP*500]
                signals=evaluate(self.histories[k],instrument,"SEK",source,at)
                # Evidence is identical across strategies at a given instrument/tick.
                decisions.append({"instrument":instrument,"source":source,
                                  "evidence_json":signals[0].evidence_json,
                                  "signals":[{k:v for k,v in asdict(s).items() if k!="evidence_json"} for s in signals]})
                for signal in signals:
                    pk=(signal.strategy,k)
                    if signal.action in (Action.BUY,Action.SELL) and pk not in self.pending:
                        self.pending[pk]=signal
            self.next_tick+=STEP
        return {"at":iso(at),"receipts":[quote_row(q) for q in receipts],
                "snapshots":{k:asdict(v) for k,v in points.items()},
                "decisions":decisions,"executions":[asdict(t) for t in executions]}

    def report(self,cutoff,ordered,steps,preview_receipts):
        # Never mutate the checkpoint for a provisional terminal mark.
        clone=deepcopy(self)
        preview=clone.step(preview_receipts,preview=True)
        points={s.id:[] for s in STRATEGIES}
        trades={s.id:[] for s in STRATEGIES}
        from itertools import chain
        for step in chain(steps,(preview,)):
            for strategy,data in step["snapshots"].items():
                points[strategy].append(snapshot_from(data))
            for data in step["executions"]:
                if data["execution"]["status"]=="filled":
                    trades[data["strategy"]].append(trade_from(data))
        results=[]
        for s in STRATEGIES:
            dd,coverage,win=_stats(points[s.id],trades[s.id])
            results.append(Result(s.id,s.version,value(clone.states[s.id],self.season.policy,clone.marks.values(),cutoff),
                                  tuple(points[s.id]),tuple(trades[s.id]),dd,coverage,win,
                                  sum(k[0]==s.id for k in clone.pending),clone.expired[s.id]))
        return Backtest(VERSION,iso(self.season.start),iso(cutoff),self.season.universe,
                        input_digest(ordered),self.season.policy,tuple(results))
