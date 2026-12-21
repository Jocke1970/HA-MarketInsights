"""Experimental Swedish daily-close signals, separate from the strict engines.

No orders, no replay, no exchange calendar inference or synthetic bars.
"""
from datetime import date,timedelta
from math import isfinite

MODEL="swedish-daily-1.0.0"
REQUIRED=50
STRATEGIES=("combined","rsi","macd","momentum","trend")

def assess_swedish_daily(listing, daily, history, quote, now):
    if listing.market_id!="SE" or listing.currency!="SEK":
        raise ValueError("Swedish listings only")
    status=daily.get("status","source_unavailable")
    points=(history or {}).get("points",[])
    dates=[date.fromisoformat(r["date"]) for r in points[-REQUIRED:]]
    gaps=[sum((a+timedelta(days=i)).weekday()<5 for i in range(1,(b-a).days))
          for a,b in zip(dates,dates[1:])]
    missing=sum(gaps)
    longest=max(gaps,default=0)
    coverage=len(dates)/(len(dates)+missing) if dates else 0
    indicators=daily.get("indicators",{})
    rsi=indicators.get("rsi14")
    fast=indicators.get("ema20")
    slow=indicators.get("ema50")
    hist=(indicators.get("macd") or {}).get("histogram")
    momentum=indicators.get("return_5_sessions_pct")
    if status=="ready":
        if len(dates)<REQUIRED or coverage<0.90 or longest>4:
            status="insufficient_coverage"
        elif not all(isinstance(v,(float,int)) and not isinstance(v,bool) and isfinite(v)
                     for v in (rsi,fast,slow,hist,momentum)):
            status="invalid_source"
        elif quote is None:
            status="quote_unavailable"
    signals=[]
    for strategy in STRATEGIES:
        action,reason="blocked",status
        if status=="ready":
            action,reason="hold","no_trigger"
            if strategy=="rsi":
                if rsi<=30: action,reason="buy","rsi_le_30"
                elif rsi>=70: action,reason="sell","rsi_ge_70"
            elif strategy=="macd":
                if hist>0: action,reason="buy","macd_histogram_positive"
                elif hist<0: action,reason="sell","macd_histogram_negative"
            elif strategy=="momentum":
                if momentum>=2: action,reason="buy","five_observed_session_momentum_ge_2_pct"
                elif momentum<=-2: action,reason="sell","five_observed_session_momentum_le_minus_2_pct"
            elif strategy=="trend":
                if fast>slow: action,reason="buy","ema20_above_ema50"
                elif fast<slow: action,reason="sell","ema20_below_ema50"
            elif strategy=="combined":
                if fast>slow and hist>0 and 30<rsi<70 and momentum>0:
                    action,reason="buy","daily_trend_macd_momentum_agree_rsi_filter"
                elif fast<slow and hist<0 and momentum<0:
                    action,reason="sell","daily_trend_macd_momentum_agree"
                else:
                    reason="mixed_indicators"
        signals.append({"strategy":strategy,"action":action,"reason":reason})
    return {"model_version":MODEL,"status":status,"instrument_id":listing.instrument_id,
            "source":"easy_stock","currency":"SEK","timeframe":"1D close",
            "watch_only":True,"simulation_only":True,"championship_eligible":False,
            "observations":len(points),"required_observations":REQUIRED,
            "sample_coverage":coverage,"unobserved_weekdays":missing,
            "max_consecutive_unobserved_weekdays":longest,"calendar_verified":False,
            "adjustment_status":daily.get("adjustment_status","unknown"),
            "identity_status":daily.get("identity_status","unverified"),
            "signal_at":daily.get("last_date"),"computed_at":now.isoformat(),
            "indicators":indicators,"signals":signals}
