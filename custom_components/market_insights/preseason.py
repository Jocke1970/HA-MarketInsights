"""Read-only recorded-data preseason replay, never executes real orders."""
from datetime import datetime, timedelta, timezone
from dataclasses import asdict
from decimal import Decimal
from .championship import seasons, standings, status
from .backtest import replay
from .portfolio import iso
from .analysis.signals import evaluate
from .analysis.series import build_series
from .analysis.engine import analyze
from .analysis.quality import window_quality

def plain(obj):
    if isinstance(obj,Decimal):
        return float(obj)
    if isinstance(obj,dict):
        return {k:plain(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple)):
        return [plain(v) for v in obj]
    return obj

def calculate(store,coins,now,watch_coins=()):
    universe=tuple(sorted((f"crypto:{c}","coingecko") for c in coins))
    season,_=seasons(universe)
    analysis={}
    for instrument,source in tuple(sorted(set(universe) | {(f"crypto:{c}","coingecko") for c in watch_coins})):
        history=store.history_as_of(instrument,"SEK",source,now-timedelta(minutes=7500),now)
        signals=evaluate(history,instrument,"SEK",source,now)
        series=build_series(history,now)
        first=signals[0]
        analysis[instrument]={"status":__import__('json').loads(first.evidence_json)['assessment']['status'],"market_score":first.market_score,"risk_score":first.risk_score,"observations":first.observations,"required_observations":96,"indicators":plain(asdict(analyze(series))),"quality":window_quality(history,now),"currency":"SEK","timeframe":"15m","signal_at":first.bucket_end,"signals":[{"strategy":s.strategy,"action":str(s.action),"reason":s.reason} for s in signals if (instrument,source) in universe or s.strategy in ("combined","rsi","macd","momentum","trend")],"watch_only":(instrument,source) not in universe}
    phase=status(season,now)
    cutoff=min(now,season.end).astimezone(timezone.utc)
    cutoff=cutoff.replace(minute=cutoff.minute//15*15,second=0,microsecond=0)
    if cutoff<=season.start:
        return {"status":"scheduled","season":season.id,"standings":[],"as_of":iso(cutoff),"analysis":analysis,"mode":"recorded_replay","official_enabled":False}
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
            "analysis":analysis,"official_enabled":False,"quote_count":len(quotes),"standings":tables.get("season",{}).get("standings",[]),
            "tables":tables,"strategies":stats,"input_digest":report.input_digest}
