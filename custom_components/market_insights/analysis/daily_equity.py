"""Daily close-based analytics; independent from intraday strategies and replay."""
from dataclasses import asdict
from datetime import date,timedelta
from math import log,sqrt
from statistics import pstdev
from zoneinfo import ZoneInfo
from .indicators import ema,rsi,macd,bollinger,return_pct,max_drawdown_pct
from .stock_focus import attention
from ..providers.easy_stock_equity import positive
from ..stock_watchlist import valid_symbol
from ..swedish_sessions import previous_daily_session

NY=ZoneInfo("America/New_York")
MODEL="daily_equity_v1"
MIN_BARS=50

def assess_daily(history,now,*,listing=None):
    if listing is None:
        identity_ok=isinstance(history,dict) and valid_symbol(history.get("symbol")) and history.get("currency")=="USD"
        currency,zone="USD",NY
    else:
        from ..market_registry import international_listing,MARKETS
        identity_ok=(isinstance(history,dict) and international_listing(listing.provider_symbol)==listing
                     and history.get("symbol")==listing.provider_symbol and history.get("currency")==listing.currency)
        currency,zone=listing.currency,ZoneInfo(MARKETS[listing.market_id].timezone)
    if now.utcoffset() is None or not identity_ok or history.get("timeframe")!="1d" or history.get("source")!="easy_stock":
        raise ValueError("Invalid daily equity input")
    points=history.get("points")
    if not isinstance(points,list) or len(points)>365:
        raise ValueError("Invalid daily points")
    today=now.astimezone(zone).date()
    dates=[]
    values=[]
    for row in points:
        if not isinstance(row,dict) or not isinstance(row.get("date"),str):
            raise ValueError("Invalid daily row")
        day=date.fromisoformat(row["date"])
        if day.isoformat()!=row["date"] or day>=today or day.weekday()>=5 or (dates and day<=dates[-1]):
            raise ValueError("Unordered, duplicate or uncompleted daily observation")
        dates.append(day)
        values.append(positive(row.get("close")))
    # Weekday gaps are diagnostic only: a full exchange calendar is unavailable.
    absent=0
    for a,b in zip(dates,dates[1:]):
        if (b-a).days>366:
            raise ValueError("Excessive historical gap")
        absent+=sum((a+timedelta(days=i)).weekday()<5 for i in range(1,(b-a).days))
    age=(today-dates[-1]).days if dates else None
    expected=previous_daily_session(now) if listing is not None and listing.market_id=="SE" else None
    stale=bool(dates) and (dates[-1]!=expected if expected else age>4)
    status="stale" if stale else "warming_up" if len(values)<MIN_BARS else "ready"
    m=macd(values)
    bands=bollinger(values)
    returns=[log(b)-log(a) for a,b in zip(values[-31:],values[-30:])] if len(values)>=31 else []
    # Observed-session volatility, not guaranteed calendar-session coverage.
    indicators={"rsi14":rsi(values),"ema20":ema(values,20),"ema50":ema(values,50),
                "ema200":ema(values,200),"macd":asdict(m) if m else None,
                "bollinger20":asdict(bands) if bands else None,
                "return_5_sessions_pct":return_pct(values,5),
                "return_20_sessions_pct":return_pct(values,20),
                "return_60_sessions_pct":return_pct(values,60),
                "volatility_30_sessions_annualized_pct":pstdev(returns)*sqrt(252)*100 if returns else None,
                "max_drawdown_pct":max_drawdown_pct(values)}
    trend="unavailable"
    if status=="ready":
        trend="bullish" if values[-1]>indicators["ema20"]>indicators["ema50"] else "bearish" if values[-1]<indicators["ema20"]<indicators["ema50"] else "mixed"
    return {"model_version":MODEL,"symbol":history["symbol"],"source":history["source"],
            "currency":currency,"timeframe":"1d","status":status,"observations":len(values),
            "required_observations":MIN_BARS,"ema200_ready":len(values)>=200,
            "first_date":dates[0].isoformat() if dates else None,
            "last_date":dates[-1].isoformat() if dates else None,"age_calendar_days":age,
            "unobserved_weekdays":absent,"calendar_verified":False,
            "identity_status":history.get("identity_status","unverified"),
            "adjustment_status":history.get("adjustment_status","unknown"),
            "trend":trend,"indicators":indicators,
            "attention":attention(values,"daily_close",dates[-1].isoformat() if dates else None,ready=status=="ready")}
