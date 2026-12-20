"""Experimental gap-aware *monitoring*, never a Championship execution model.

The adaptive horizon uses 96 real closes over 24–30 hours. No price is
generated for a missing bucket.
Elapsed UTC bucket steps change smoothing weights; RSI uses the net observed
change per elapsed step (the within-gap path is unknown). Exact 60-minute
momentum requires both endpoints. Volatility uses only observed adjacent
15-minute returns; the largest known net move includes gap-spanning moves.
Drawdown is an observed lower bound. Scores are provisional, not calibrated
forecast confidence. The strict engine and its evidence remain untouched.
"""
from math import isfinite, log, tanh
from statistics import pstdev
from .monitoring_window import select_window, WINDOW, INTERVAL, MAX_WINDOW
from .indicators import max_drawdown_pct

MODEL_VERSION = "crypto-monitor-0.2.0"
STRATEGIES = ("combined", "rsi", "macd", "momentum", "trend")


def _ema(samples, period):
    """EMA seeded from real samples, then weighted by elapsed bucket steps."""
    if len(samples) < period:
        return []
    value = sum(v for _, v in samples[:period]) / period
    prev = samples[period - 1][0]
    out = [(prev, value)]
    alpha = 2 / (period + 1)
    for k, price in samples[period:]:
        elapsed = k - prev
        weight = alpha if elapsed == 1 else 1 - (1 - alpha) ** elapsed
        value += weight * (price - value)
        out.append((k, value))
        prev = k
    return out


def _rsi(samples, period=14):
    if len(samples) <= period:
        return None
    changes = [(b-a, bv-av) for (a,av),(b,bv) in zip(samples,samples[1:])]
    seed = changes[:period]
    elapsed = sum(n for n, _ in seed)
    gain = sum(max(c,0) for _,c in seed) / elapsed
    loss = sum(max(-c,0) for _,c in seed) / elapsed
    for n, change in changes[period:]:
        if n == 1:
            gain = (gain * (period-1) + max(change,0)) / period
            loss = (loss * (period-1) + max(-change,0)) / period
        else:
            decay = ((period-1)/period) ** n
            rate = change / n
            gain = decay * gain + (1-decay) * max(rate,0)
            loss = decay * loss + (1-decay) * max(-rate,0)
    return (50.0 if gain == 0 else 100.0) if loss == 0 else 100-100/(1+gain/loss)


def _macd(samples):
    fast, slow = dict(_ema(samples,12)), _ema(samples,26)
    lines = [(k,fast[k]-v) for k,v in slow]
    signal = _ema(lines,9)
    if not signal:
        return None
    line, sig = lines[-1][1], signal[-1][1]
    return {"line":line,"signal":sig,"histogram":line-sig}


def _risk(value, scale):
    return min(100.0, max(0.0, value/scale*100))


def _direction(value, scale):
    return 50+50*tanh(value/scale)


def _signals(status, indicators, market_score, risk_score):
    result = []
    def add(strategy, action, reason):
        result.append({"strategy":strategy,"action":action,"reason":reason})
    if status not in ("ready","degraded"):
        return [{"strategy":s,"action":"blocked","reason":status} for s in STRATEGIES]
    if market_score is None or risk_score is None:
        add("combined","blocked","missing_exact_momentum_or_score")
    elif market_score <= 35:
        add("combined","sell","market_score_le_35")
    elif market_score >= 65 and risk_score < 70:
        add("combined","buy","market_score_ge_65_risk_lt_70")
    else:
        add("combined","hold","high_risk_buy_filter" if market_score >= 65 else "no_trigger")
    rsi = indicators["rsi14"]
    add("rsi","buy" if rsi<=30 else "sell" if rsi>=70 else "hold",
        "rsi_le_30" if rsi<=30 else "rsi_ge_70" if rsi>=70 else "no_trigger")
    h = indicators["macd"]["histogram"]
    add("macd","buy" if h>0 else "sell" if h<0 else "hold",
        "macd_histogram_positive" if h>0 else "macd_histogram_negative" if h<0 else "no_trigger")
    momentum = indicators["momentum_pct"]
    if momentum is None:
        add("momentum","blocked","missing_exact_60m_reference")
    else:
        add("momentum","buy" if momentum>=1 else "sell" if momentum<=-1 else "hold",
            "momentum_ge_1_pct" if momentum>=1 else "momentum_le_minus_1_pct" if momentum<=-1 else "no_trigger")
    f,s=indicators["ema20"],indicators["ema50"]
    add("trend","buy" if f>s else "sell" if f<s else "hold",
        "ema20_above_ema50" if f>s else "ema20_below_ema50" if f<s else "no_trigger")
    return result


def monitor(quotes, as_of):
    """Pure point-in-time comparison candidate, not an order or replay input."""
    w = select_window(quotes, as_of)
    latest = w.points[-1] if w.points else None
    data = {"model_version":MODEL_VERSION,"profile":w.profile,
            "monitoring_only":True,"simulation_only":True,
            "status":w.status,"observations":len(w.points),
            "required_observations":WINDOW,"coverage":w.coverage,
            "window_buckets":w.window_buckets,"window_minutes":w.window_buckets*INTERVAL,
            "observation_completion":len(w.points)/WINDOW,
            "max_window_buckets":MAX_WINDOW,
            "data_quality_pct":round(w.coverage*100,2),
            "interval_minutes":INTERVAL,"currency":"SEK",
            "timeframe":"15m · adaptive monitoring",
            "signal_at":w.window_end.isoformat(),"computed_at":as_of.isoformat(),
            "window_start":w.window_start.isoformat(),"window_end":w.window_end.isoformat(),
            "latest_observed_at":latest.observed_at.isoformat() if latest else None,
            "latest_received_at":latest.received_at.isoformat() if latest else None,
            "missing_buckets":[t.isoformat() for t in w.missing_buckets],
            "contiguous_buckets":w.contiguous_buckets,"max_consecutive_gaps":w.max_gap,
            "market_score":None,"risk_score":None,"indicators":{},
            "adjacent_return_count":0,"gap_spanning_move_count":0}
    if w.status not in ("ready","degraded"):
        data["signals"] = _signals(w.status,{},None,None)
        return data
    samples = [(int(q.observed_at.timestamp())//(INTERVAL*60),float(q.price)) for q in w.points]
    if any(not isfinite(v) or v<=0 for _,v in samples):
        data.update(status="invalid_series",signals=_signals("invalid_series",{},None,None))
        return data
    values = [v for _,v in samples]
    closes = dict(samples)
    last_k,price = samples[-1]
    ref = closes.get(last_k-4)
    momentum = (price/ref-1)*100 if ref is not None else None
    e20,e50 = _ema(samples,20)[-1][1],_ema(samples,50)[-1][1]
    rsi,macd = _rsi(samples),_macd(samples)
    last20 = [closes[k] for k in range(last_k-19,last_k+1) if k in closes]
    # Do not silently substitute a shorter sample-count Bollinger window.
    bands = None
    if len(last20)==20:
        mean,spread = sum(last20)/20,pstdev(last20)*2
        bands = {"middle":mean,"upper":mean+spread,"lower":mean-spread}
    moves = [(b-a,log(bv)-log(av)) for (a,av),(b,bv) in zip(samples,samples[1:])]
    adjacent = [r for n,r in moves if n==1]
    drawdown = max_drawdown_pct(values)
    volatility = pstdev(adjacent)*100
    largest = max(abs(r)*100 for _,r in moves)
    # Keep nominal scales for comparison with strict v1. Missing path raises
    # uncertainty; the known gap-spanning net move is never treated as zero.
    risk = round(.45*_risk(volatility,1)+.35*_risk(drawdown,10)+.20*_risk(largest,3),2)
    market = (round(.35*_direction((e20/e50-1)*100,1)+
                    .25*_direction(macd["histogram"]/price*100,.25)+
                    .25*_direction(momentum,1)+.15*rsi,2)
              if momentum is not None else None)
    indicators = {"observations":len(samples),"interval_minutes":INTERVAL,
                  "missing_buckets":len(w.missing_buckets),
                  "rsi14":rsi,"ema20":e20,"ema50":e50,"ema200":None,"macd":macd,
                  "bollinger20":bands,"momentum_pct":momentum,
                  "max_drawdown_pct":drawdown,"adjacent_volatility_pct":volatility,
                  "largest_observed_move_pct":largest}
    data.update(indicators=indicators,market_score=market,risk_score=risk,
                adjacent_return_count=len(adjacent),gap_spanning_move_count=len(moves)-len(adjacent),
                signals=_signals(w.status,indicators,market,risk))
    return data
