"""Research-only observed-sample candidate; never produces execution intents."""
from dataclasses import asdict
from math import log, tanh
from statistics import pstdev
from .monitoring_window import select_window
from .monitoring_analysis import _signals
from .engine import analyze
from .series import PriceSeries

def compare_candidate(quotes, as_of):
    w=select_window(quotes,as_of)
    out={"model_version":"observed-sample-candidate-0.1",
         "experimental":True,"execution_eligible":False,
         "status":w.status,"observations":len(w.points),
         "window_buckets":w.window_buckets,"missing_buckets":len(w.missing_buckets),
         "coverage":w.coverage,"max_consecutive_gaps":w.max_gap,
         "momentum_basis":"four_observed_intervals",
         "indicators":{},"market_score":None,"risk_score":None,"signals":[]}
    if w.status not in ("ready","degraded"):
        out["signals"]=_signals(w.status,{},None,None)
        return out
    values=tuple(float(q.price) for q in w.points)
    # Engine indicators operate on observed sequence order. Real timestamps
    # are retained; no fabricated quote or calendar bucket is created.
    series=PriceSeries(values,tuple(q.observed_at for q in w.points),
                       len(w.missing_buckets),15)
    a=analyze(series)
    direction=lambda x,scale:50+50*tanh(x/scale)
    risk_component=lambda x,scale:min(100.0,max(0.0,x/scale*100))
    changes=[log(y)-log(x) for x,y in zip(values,values[1:])]
    volatility=pstdev(changes)*100
    largest=max(abs(x)*100 for x in changes)
    score=round(.35*direction((a.ema20/a.ema50-1)*100,1)+
                .25*direction(a.macd.histogram/values[-1]*100,.25)+
                .25*direction(a.momentum_pct,1)+.15*a.rsi14,2)
    risk=round(.45*risk_component(volatility,1)+
               .35*risk_component(a.max_drawdown_pct,10)+
               .20*risk_component(largest,3),2)
    indicators=asdict(a)
    out.update(indicators=indicators,market_score=score,risk_score=risk,
               signals=_signals(w.status,indicators,score,risk))
    return out
