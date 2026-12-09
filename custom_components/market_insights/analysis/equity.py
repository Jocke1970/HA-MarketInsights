"""Read-only US equity sample signals, separate from crypto competition.
Use actual observed regular-session samples, not invented overnight bars.
No claim that sampled quotes are exchange daily closes.
"""
from datetime import timedelta,time
from zoneinfo import ZoneInfo
from dataclasses import asdict
from .series import PriceSeries
from .engine import analyze
from .stock_focus import attention

NY=ZoneInfo("America/New_York")
REQUIRED=96
STRATEGIES=("combined","rsi","macd","momentum","trend")

def assess_equity(quotes,now,market_open):
    buckets={}
    for q in sorted(quotes,key=lambda q:(q.observed_at,q.received_at)):
        if q.received_at>now or q.observed_at>=now or not q.instrument_id.startswith("equity:XNAS:") or q.currency!="USD" or q.source!="twelve_data":
            continue
        local=q.observed_at.astimezone(NY)
        if local.weekday()>=5 or not time(9,30)<local.time()<=time(16):
            continue
        # End-stamped observed quote belongs to its preceding half-hour bin.
        bucket=int((q.observed_at.timestamp()-1)//1800)
        if (bucket+1)*1800>now.timestamp():
            continue
        buckets[bucket]=q
    samples=list(buckets.values())[-500:]
    # Detect missing bins within observed sessions; do not assume holidays trade.
    recent=samples[-REQUIRED:]
    missing=0
    for left,right in zip(recent,recent[1:]):
        l,r=left.observed_at,right.observed_at
        if l.astimezone(NY).date()==r.astimezone(NY).date():
            missing+=max(0,int((r.timestamp()-1)//1800)-int((l.timestamp()-1)//1800)-1)
    coverage=len(recent)/(len(recent)+missing) if recent else 0.0
    series=PriceSeries(tuple(float(q.price) for q in samples),tuple(q.observed_at for q in samples),0,30)
    a=analyze(series)
    last=samples[-1].observed_at if samples else None
    status="warming_up" if len(samples)<REQUIRED else "ready"
    if last and (now-last>timedelta(days=4) or (market_open is True and now-last>timedelta(minutes=90))):
        status="stale"
    elif market_open is None and status=="ready":
        status="market_status_unknown"
    if status=="ready" and coverage<.9:
        status="insufficient_coverage"
    signals=[]
    for strategy in STRATEGIES:
        action,reason="blocked",status
        if status=="ready":
            action,reason="hold","no_trigger"
            if strategy=="rsi":
                if a.rsi14<=30: action,reason="buy","rsi_le_30"
                elif a.rsi14>=70: action,reason="sell","rsi_ge_70"
            elif strategy=="macd":
                if a.macd.histogram>0: action,reason="buy","macd_histogram_positive"
                elif a.macd.histogram<0: action,reason="sell","macd_histogram_negative"
            elif strategy=="momentum":
                if a.momentum_pct>=1: action,reason="buy","four_sample_momentum_ge_1_pct"
                elif a.momentum_pct<=-1: action,reason="sell","four_sample_momentum_le_minus_1_pct"
            elif strategy=="trend":
                if a.ema20>a.ema50: action,reason="buy","ema20_above_ema50"
                elif a.ema20<a.ema50: action,reason="sell","ema20_below_ema50"
            elif strategy=="combined":
                if a.ema20>a.ema50 and a.macd.histogram>0 and 30<a.rsi14<70 and a.momentum_pct>0:
                    action,reason="buy","trend_macd_momentum_agree_rsi_filter"
                elif a.ema20<a.ema50 and a.macd.histogram<0 and a.momentum_pct<0:
                    action,reason="sell","trend_macd_momentum_agree"
                else:
                    reason="mixed_indicators"
        signals.append({"strategy":strategy,"action":action,"reason":reason})
    focus_ready=(status=="ready" and market_open is True and last is not None
                 and now-last<=timedelta(minutes=90))
    # The latest move must be between consecutive bins of the same session.
    # Other sampled metrics span observed sessions, not elapsed clock time.
    if len(samples)<2 or samples[-2].observed_at.astimezone(NY).date()!=last.astimezone(NY).date() or int((last.timestamp()-1)//1800)-int((samples[-2].observed_at.timestamp()-1)//1800)!=1:
        focus_ready=False
    focus=attention(list(series.closes),"sampled_30m",last.isoformat() if last else None,ready=focus_ready)
    return {"attention":focus,"status":status,"observations":len(samples),"required_observations":REQUIRED,
            "sample_coverage":coverage,"missing_session_bins":missing,"currency":"USD","timeframe":"30m sampled US session","signal_at":last.isoformat() if last else None,
            "market_open":market_open,"watch_only":True,"model_version":"equity-sample-1.0.0",
            "indicators":asdict(a),"signals":signals}
