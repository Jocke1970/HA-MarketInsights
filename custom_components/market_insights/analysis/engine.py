"""Compute indicators without generating trade recommendations."""
from dataclasses import dataclass
from .indicators import ema, rsi, macd, bollinger, return_pct, max_drawdown_pct, Macd, Bands
from .series import PriceSeries

@dataclass(frozen=True)
class Analysis:
    observations: int
    interval_minutes: int
    missing_buckets: int
    rsi14: float | None
    ema20: float | None
    ema50: float | None
    ema200: float | None
    macd: Macd | None
    bollinger20: Bands | None
    momentum_pct: float | None
    max_drawdown_pct: float | None

def analyze(series: PriceSeries):
    v=series.closes
    return Analysis(len(v),series.interval_minutes,series.missing_buckets,
                    rsi(v),ema(v,20),ema(v,50),ema(v,200),macd(v),
                    bollinger(v),return_pct(v,4),max_drawdown_pct(v))
