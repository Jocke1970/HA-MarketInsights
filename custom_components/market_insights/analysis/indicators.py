"""Close-price indicators; no synthetic bars or future observations."""
from dataclasses import dataclass
from math import isfinite, sqrt
from statistics import pstdev
from typing import Sequence

def _validate(values):
    if any(not isfinite(v) or v <= 0 for v in values):
        raise ValueError("Prices must be finite and positive")

def sma(values, period):
    if period < 1:
        raise ValueError("Invalid period")
    _validate(values)
    return sum(values[-period:]) / period if len(values) >= period else None

def _ema_series(values, period):
    if period < 1:
        raise ValueError("Invalid period")
    if len(values) < period:
        return []
    value = sum(values[:period]) / period
    result = [value]
    alpha = 2 / (period + 1)
    for price in values[period:]:
        value += alpha * (price - value)
        result.append(value)
    return result

def ema(values, period):
    _validate(values)
    series = _ema_series(values, period)
    return series[-1] if series else None

def rsi(values, period=14):
    if period < 1:
        raise ValueError("Invalid period")
    _validate(values)
    if len(values) <= period:
        return None
    changes = [b-a for a,b in zip(values, values[1:])]
    gain = sum(max(c,0) for c in changes[:period]) / period
    loss = sum(max(-c,0) for c in changes[:period]) / period
    for c in changes[period:]:
        gain = (gain*(period-1)+max(c,0))/period
        loss = (loss*(period-1)+max(-c,0))/period
    if loss == 0:
        return 50.0 if gain == 0 else 100.0
    return 100 - 100/(1+gain/loss)

@dataclass(frozen=True)
class Macd:
    line: float
    signal: float
    histogram: float

def macd(values, fast=12, slow=26, signal=9):
    if not 0 < fast < slow or signal < 1:
        raise ValueError("Invalid MACD periods")
    _validate(values)
    if len(values) < slow+signal-1:
        return None
    f = _ema_series(values, fast)
    s = _ema_series(values, slow)
    lines = [a-b for a,b in zip(f[slow-fast:],s)]
    sig = _ema_series(lines,signal)[-1]
    return Macd(lines[-1],sig,lines[-1]-sig)

@dataclass(frozen=True)
class Bands:
    middle: float
    upper: float
    lower: float

def bollinger(values, period=20, deviations=2):
    if period < 2 or not isfinite(deviations) or deviations < 0:
        raise ValueError("Invalid bands settings")
    mean = sma(values,period)
    if mean is None:
        return None
    spread = pstdev(values[-period:])*deviations
    return Bands(mean,mean+spread,mean-spread)

def return_pct(values, periods=1):
    if periods < 1:
        raise ValueError("Invalid return period")
    _validate(values)
    return (values[-1]/values[-periods-1]-1)*100 if len(values)>periods else None

def max_drawdown_pct(values):
    _validate(values)
    if not values:
        return None
    peak = values[0]
    worst = 0.0
    for price in values:
        peak = max(peak,price)
        worst = max(worst,(1-price/peak)*100)
    return worst
