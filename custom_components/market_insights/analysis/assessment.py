"""Versioned, explainable experimental scores; not probabilities or trade orders."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite, log, tanh
from statistics import pstdev
from .engine import analyze
from .indicators import max_drawdown_pct

MODEL_VERSION = "1.0.0"
MIN_BARS = 50
WINDOW = 96
INTERVAL = 15

@dataclass(frozen=True)
class Component:
    name: str
    weight: float
    value: float
    contribution: float

@dataclass(frozen=True)
class Assessment:
    model_version: str
    status: str
    observations: int
    coverage: float
    market_score: float | None = None
    risk_score: float | None = None
    direction: str | None = None
    risk_level: str | None = None
    market_components: tuple[Component, ...] = ()
    risk_components: tuple[Component, ...] = ()

def _component(name, weight, value):
    return Component(name, weight, value, weight * value)

def _direction(value, scale):
    return 50 + 50*tanh(value/scale)

def _risk(value, scale):
    return min(100.0, max(0.0, value/scale*100))

def assess(series, as_of: datetime):
    """Assess completed contiguous 15-minute crypto samples, at a known time."""
    if as_of.utcoffset() is None:
        raise ValueError("Timezone-aware decision time required")
    values, times = series.closes, series.timestamps
    count = len(values)
    coverage = min(count/WINDOW, 1.0)
    def unavailable(status):
        return Assessment(MODEL_VERSION,status,count,coverage)
    if series.interval_minutes != INTERVAL:
        return unavailable("unsupported_interval")
    if len(times) != count or any(not isfinite(v) or v <= 0 for v in values):
        return unavailable("invalid_series")
    step = timedelta(minutes=INTERVAL)
    if any(t.utcoffset() is None for t in times):
        return unavailable("invalid_series")
    if any(b-a != step for a,b in zip(times,times[1:])):
        return unavailable("invalid_series")
    if times and (times[-1] > as_of or as_of-times[-1] >= step):
        return unavailable("stale_or_future")
    if count < MIN_BARS:
        return unavailable("warming_up")
    # Fixed window avoids changing risk horizon as history accumulates.
    if count < WINDOW:
        return unavailable("warming_up_risk")
    v = values[-WINDOW:]
    a = analyze(type(series)(v,times[-WINDOW:],series.missing_buckets,INTERVAL))
    price = v[-1]
    market = (
        _component("ema20_vs_ema50", .35, _direction((a.ema20/a.ema50-1)*100, 1.0)),
        _component("macd_histogram", .25, _direction(a.macd.histogram/price*100, .25)),
        _component("four_bar_momentum", .25, _direction(a.momentum_pct, 1.0)),
        _component("rsi_direction", .15, a.rsi14),
    )
    returns = [log(b)-log(a) for a,b in zip(v,v[1:])]
    volatility = pstdev(returns)*100
    drawdown = max_drawdown_pct(v)
    largest_move = max(abs(r)*100 for r in returns)
    risk = (
        _component("bar_volatility", .45, _risk(volatility, 1.0)),
        _component("window_drawdown", .35, _risk(drawdown, 10.0)),
        _component("largest_bar_move", .20, _risk(largest_move, 3.0)),
    )
    ms = round(sum(c.contribution for c in market),2)
    rs = round(sum(c.contribution for c in risk),2)
    direction = "bullish" if ms >= 65 else "bearish" if ms <= 35 else "neutral"
    level = "high" if rs >= 70 else "medium" if rs >= 35 else "low"
    return Assessment(MODEL_VERSION,"ready",count,coverage,ms,rs,direction,level,market,risk)
