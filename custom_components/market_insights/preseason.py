"""Read-only recorded-data preseason replay, never executes real orders."""
from datetime import datetime, timedelta, timezone
from dataclasses import asdict
from decimal import Decimal
from .championship import seasons, standings, status
from .backtest import replay
from .portfolio import iso

def plain(obj):
    if isinstance(obj,Decimal):
        return float(obj)
    if isinstance(obj,dict):
        return {k:plain(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple)):
        return [plain(v) for v in obj]
    return obj

def calculate(store,coins,now):
    universe=tuple(sorted((f"crypto:{c}","coingecko") for c in coins))
    season,_=seasons(universe)
    phase=status(season,now)
    cutoff=min(now,season.end).astimezone(timezone.utc)
    cutoff=cutoff.replace(minute=cutoff.minute//15*15,second=0,microsecond=0)
    if cutoff<=season.start:
        return {"status":"scheduled","season":season.id,"standings":[],"as_of":iso(cutoff)}
    quotes=[]
    for instrument,source in universe:
        quotes.extend(store.history_as_of(instrument,"SEK",source,season.start-timedelta(minutes=7500),cutoff))
    report=replay(quotes,season.start,cutoff,universe,season.policy)
    tables={}
    for kind in ("day","week","month","season"):
        table=standings(season,report,kind,cutoff)
        if table:
            tables[kind]=plain(asdict(table))
    stats={r.strategy:{"equity":plain(r.final.equity),"return_pct":plain(r.final.return_pct),
                       "trades":len(r.trades),"fees":plain(r.final.fees_paid),
                       "max_drawdown_pct":plain(r.max_drawdown_pct),"coverage":plain(r.valuation_coverage)}
           for r in report.results}
    return {"status":phase,"season":season.id,"as_of":iso(cutoff),"mode":"recorded_replay",
            "quote_count":len(quotes),"standings":tables.get("season",{}).get("standings",[]),
            "tables":tables,"strategies":stats,"input_digest":report.input_digest}
