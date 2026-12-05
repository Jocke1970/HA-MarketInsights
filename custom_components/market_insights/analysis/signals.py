"""Deterministic, simulation-only strategy decisions from point-in-time quotes."""
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from hashlib import sha256
import json
from .assessment import assess, INTERVAL, WINDOW
from .engine import analyze
from .series import build_series

class Action(StrEnum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"
    BLOCKED = "blocked"

@dataclass(frozen=True)
class Strategy:
    id: str
    version: str = "1.0.0"

STRATEGIES = tuple(Strategy(s) for s in (
    "combined", "rsi", "macd", "momentum", "trend", "buy_hold", "random", "cash_only"
))

@dataclass(frozen=True)
class Signal:
    strategy: str
    strategy_version: str
    model_version: str
    instrument: str
    currency: str
    source: str
    decision_at: str
    bucket_end: str
    action: Action
    reason: str
    market_score: float | None
    risk_score: float | None
    observations: int
    reference_price: str | None
    input_digest: str
    evidence_json: str
    simulation_only: bool = True

def _iso(t):
    return t.astimezone(timezone.utc).isoformat(timespec="microseconds")

def evaluate(quotes, instrument, currency, source, as_of):
    """Generate one decision per strategy for the given known-data snapshot.

    BUY/SELL are hypothetical intents, not fills. Portfolio checks and
    execution at a later eligible quote belong to a separate engine.
    """
    if as_of.utcoffset() is None:
        raise ValueError("Timezone-aware decision time required")
    if not instrument.startswith("crypto:") or currency != "SEK":
        raise ValueError("Only SEK crypto strategies are supported")
    quotes = tuple(quotes)
    if any((q.instrument_id,q.currency,q.source)!=(instrument,currency,source) for q in quotes):
        raise ValueError("Mixed quote identity")
    series = build_series(quotes,as_of,INTERVAL,500)
    assessment = assess(series,as_of)
    # Restrict evidence and rules to the same fixed window as the score.
    from .series import PriceSeries
    window = PriceSeries(series.closes[-WINDOW:],series.timestamps[-WINDOW:],series.missing_buckets,INTERVAL)
    indicators = analyze(window)
    boundary = datetime.fromtimestamp(int(as_of.timestamp())//(INTERVAL*60)*(INTERVAL*60),timezone.utc)
    eligible = sorted((q for q in quotes if q.received_at<=as_of and boundary-timedelta(minutes=WINDOW*INTERVAL)<=q.observed_at<boundary),key=lambda q:(q.observed_at,q.received_at))
    evidence = {"assessment":asdict(assessment),"indicators":asdict(indicators),
                "closes":[[ _iso(t),v] for t,v in zip(window.timestamps,window.closes)],
                "quotes":[[_iso(q.observed_at),_iso(q.received_at),str(q.price)] for q in eligible]}
    evidence_json = json.dumps(evidence,sort_keys=True,separators=(",",":"),allow_nan=False)
    digest = sha256(evidence_json.encode()).hexdigest()
    latest = max(eligible,key=lambda q:(q.observed_at,q.received_at),default=None)
    fresh = latest is not None and latest.is_fresh(as_of,timedelta(minutes=30))
    result = []
    for strategy in STRATEGIES:
        action, reason = Action.HOLD,"no_trigger"
        if strategy.id == "cash_only":
            reason = "cash_benchmark"
        elif not fresh:
            action,reason = Action.BLOCKED,"stale_or_missing_quote"
        elif assessment.status != "ready":
            action,reason = Action.BLOCKED,assessment.status
        else:
            ms,rs = assessment.market_score,assessment.risk_score
            if strategy.id == "combined":
                if ms<=35: action,reason=Action.SELL,"market_score_le_35"
                elif ms>=65 and rs<70: action,reason=Action.BUY,"market_score_ge_65_risk_lt_70"
                elif ms>=65: reason="high_risk_buy_filter"
            elif strategy.id == "rsi":
                if indicators.rsi14<=30: action,reason=Action.BUY,"rsi_le_30"
                elif indicators.rsi14>=70: action,reason=Action.SELL,"rsi_ge_70"
            elif strategy.id == "macd":
                h=indicators.macd.histogram
                if h>0: action,reason=Action.BUY,"macd_histogram_positive"
                elif h<0: action,reason=Action.SELL,"macd_histogram_negative"
            elif strategy.id == "momentum":
                if indicators.momentum_pct>=1: action,reason=Action.BUY,"momentum_ge_1_pct"
                elif indicators.momentum_pct<=-1: action,reason=Action.SELL,"momentum_le_minus_1_pct"
            elif strategy.id == "trend":
                if indicators.ema20>indicators.ema50: action,reason=Action.BUY,"ema20_above_ema50"
                elif indicators.ema20<indicators.ema50: action,reason=Action.SELL,"ema20_below_ema50"
            elif strategy.id == "buy_hold":
                action,reason=Action.BUY,"benchmark_entry_intent"
            elif strategy.id == "random":
                seed="|".join((strategy.version,instrument,currency,source,_iso(boundary)))
                n=int(sha256(seed.encode()).hexdigest()[:16],16)%3
                action=(Action.HOLD,Action.BUY,Action.SELL)[n]
                reason="deterministic_random_benchmark"
        result.append(Signal(strategy.id,strategy.version,assessment.model_version,instrument,currency,source,
                             _iso(as_of),_iso(boundary),action,reason,assessment.market_score,assessment.risk_score,
                             assessment.observations,str(latest.price) if latest else None,digest,evidence_json))
    return tuple(result)
