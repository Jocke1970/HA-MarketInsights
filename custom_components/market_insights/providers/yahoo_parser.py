"""Validate exact index identity and retain historical bars separately."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from ..models import Quote

INDICES = {
    "^OMX": ("OMXS30","SEK","STO"), "^GDAXI": ("DAX","EUR","GER"),
    "^FTSE": ("FTSE 100","GBP","FGI"), "^GSPC": ("S&P 500","USD","SNP"),
    "^NDX": ("Nasdaq 100","USD","NIM"), "^DJI": ("Dow Jones","USD","DJI"),
    "^N225": ("Nikkei 225","JPY","OSA"), "^HSI": ("Hang Seng","HKD","HKG"),
    "^VIX": ("VIX","USD","CXI"),
}

def parse(symbol, payload, received):
    name,currency,exchange = INDICES[symbol]
    chart = payload["chart"]
    if chart.get("error"):
        raise ValueError("Provider error")
    result = chart["result"][0]
    meta = result["meta"]
    if (meta.get("symbol"),meta.get("instrumentType"),meta.get("currency"),meta.get("exchangeName")) != (symbol,"INDEX",currency,exchange):
        raise ValueError("Unexpected index identity")
    observed = datetime.fromtimestamp(meta["regularMarketTime"],timezone.utc)
    q = Quote("index:"+symbol,currency,Decimal(str(meta["regularMarketPrice"])),observed,received,"yahoo_finance")
    prev = Decimal(str(meta.get("previousClose")))
    if not prev.is_finite() or prev <= 0:
        raise ValueError("Invalid previous close")
    tz = ZoneInfo(meta["exchangeTimezoneName"])
    session = meta["currentTradingPeriod"]["regular"]
    start,end = (datetime.fromtimestamp(session[k],timezone.utc) for k in ("start","end"))
    if end <= start:
        raise ValueError("Invalid session")
    # Never infer OPEN from broad bounds: lunch breaks and holidays remain unverified.
    status = "unknown"
    if received.astimezone(tz).weekday() >= 5:
        status = "closed_weekend"
    elif start.astimezone(tz).date() == received.astimezone(tz).date() and received >= end:
        status = "outside_reported_session"
    stamps = result.get("timestamp",[])
    closes = result["indicators"]["quote"][0]["close"]
    if len(stamps)!=len(closes) or len(stamps)>1000 or meta.get("dataGranularity")!="15m":
        raise ValueError("Invalid chart")
    points={}
    for ts,value in zip(stamps,closes):
        if value is None:
            continue
        at=datetime.fromtimestamp(ts,timezone.utc)+timedelta(minutes=15)
        if at>received:
            continue
        price=Decimal(str(value))
        if price.is_finite() and price>0:
            points[at.isoformat()]=str(price)
    return q,{"symbol":symbol,"index_name":name,"exchange":exchange,"exchange_timezone":tz.key,
              "previous_close":float(prev),"change_percent":float((q.price/prev-1)*100),
              "session_start":start.isoformat(),"session_end":end.isoformat(),"session_status":status,
              "chart_points":sorted(points.items()),"chart_interval_minutes":15}
