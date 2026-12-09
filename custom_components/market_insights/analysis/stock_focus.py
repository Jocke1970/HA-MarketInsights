"""Experimental attention, not direction, probability or a trading signal.

Comparable only within the same profile. No missing-feature imputation.
"""
from math import isfinite,log
from statistics import pstdev

VERSION="stock-focus-1.0.0"
WEIGHTS={"move":25,"momentum":20,"volume":20,"breakout":15,"relative_strength":10,"volatility":10}
PROFILES={
    "daily_close": {"move":3.0,"momentum":8.0,"volatility":3.0,"lookback":5,"move_bars":1},
    "sampled_30m": {"move":1.0,"momentum":3.0,"volatility":1.0,"lookback":4,"move_bars":1},
}
def attention(values,profile,as_of,*,ready):
    p=PROFILES[profile]
    out={"model_version":VERSION,"profile":profile,"as_of":as_of,
         "status":"unavailable","score":None,"direction":"unknown","components":{},
         "coverage_weight_pct":0,"missing_features":list(WEIGHTS)}
    if not ready or len(values)<31 or not all(isinstance(v,(int,float)) and not isinstance(v,bool) and isfinite(v) and v>0 for v in values[-31:]):
        return out
    v=values[-31:]
    move=(v[-1]/v[-2]-1)*100
    momentum=(v[-1]/v[-1-p["lookback"]]-1)*100
    high,low=max(v[-21:-1]),min(v[-21:-1])
    breakout="up" if v[-1]>high else "down" if v[-1]<low else "none"
    volatility=pstdev([log(y)-log(x) for x,y in zip(v,v[1:])])*100
    def scaled(value,cap):
        return min(1.0,abs(value)/cap)
    metrics={
        "move":(move,scaled(move,p["move"])),
        "momentum":(momentum,scaled(momentum,p["momentum"])),
        "breakout":(breakout,1.0 if breakout!="none" else 0.0),
        "volatility":(volatility,scaled(volatility,p["volatility"])),
    }
    available=sum(WEIGHTS[k] for k in metrics)
    raw=sum(WEIGHTS[k]*factor for k,(value,factor) in metrics.items())/available*100
    # Deliberately coarse five-point bands, not a probability.
    score=min(100,max(0,int(raw/5+0.5)*5))
    return {**out,"status":"partial","score":score,"direction":"up" if move>0 else "down" if move<0 else "flat",
            "coverage_weight_pct":available,"missing_features":[k for k in WEIGHTS if k not in metrics],
            "components":{k:{"value":round(value,3) if isinstance(value,float) else value,
                             "weight":WEIGHTS[k],"contribution":round(WEIGHTS[k]*factor,2)}
                          for k,(value,factor) in metrics.items()},
            "move_pct":round(move,3),"momentum_pct":round(momentum,3),"breakout":breakout,
            "volatility_pct":round(volatility,3)}
