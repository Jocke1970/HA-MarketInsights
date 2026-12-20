"""Read-only recorded-data preseason replay, never executes real orders."""
from datetime import datetime, timedelta, timezone
from dataclasses import asdict,replace
from time import perf_counter
from decimal import Decimal
from .championship import seasons, standings, status
from .backtest import replay
from .portfolio import iso
from .analysis.signals import evaluate
from .analysis.series import build_series
from .analysis.engine import analyze
from .analysis.quality import window_quality
from .analysis.monitoring_analysis import monitor
import logging

_LOGGER = logging.getLogger(__name__)

def plain(obj):
    if isinstance(obj,Decimal):
        return float(obj)
    if isinstance(obj,dict):
        return {k:plain(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple)):
        return [plain(v) for v in obj]
    return obj

def calculate(store,coins,now,watch_coins=(),persistent=None,*,analysis_only=False):
    started=perf_counter()
    universe=tuple(sorted((f"crypto:{c}","coingecko") for c in coins))
    season,_=seasons(universe)
    analysis={}
    for instrument,source in tuple(sorted(set(universe) | {(f"crypto:{c}","coingecko") for c in watch_coins})):
        history=store.history_as_of(instrument,"SEK",source,now-timedelta(minutes=7500),now)
        signals=evaluate(history,instrument,"SEK",source,now)
        series=build_series(history,now)
        first=signals[0]
        analysis[instrument]={"status":__import__('json').loads(first.evidence_json)['assessment']['status'],"market_score":first.market_score,"risk_score":first.risk_score,"observations":first.observations,"required_observations":96,"indicators":plain(asdict(analyze(series))),"quality":window_quality(history,now),"currency":"SEK","timeframe":"15m","signal_at":first.bucket_end,"signals":[{"strategy":s.strategy,"action":str(s.action),"reason":s.reason} for s in signals if (instrument,source) in universe or s.strategy in ("combined","rsi","macd","momentum","trend")],"watch_only":(instrument,source) not in universe}
        # Supplemental monitoring is display-only, isolated from replay, strict
        # sensor metrics and official readiness. It never writes quote/intent data.
        if analysis[instrument]["quality"]["status"]=="data_gaps":
            try:
                analysis[instrument]["monitoring"]=monitor(history,now)
            except Exception:
                _LOGGER.exception("Experimental monitoring unavailable for %s",instrument)
    if analysis_only:
        return {"status":"storage_error","season":season.id,"standings":[],"analysis":analysis,
                "mode":"persistent_preseason","official_enabled":False}
    phase=status(season,now)
    cutoff=min(now,season.end).astimezone(timezone.utc)
    cutoff=cutoff.replace(minute=cutoff.minute//15*15,second=0,microsecond=0)
    if cutoff<=season.start:
        return {"status":"scheduled","season":season.id,"standings":[],"as_of":iso(cutoff),"analysis":analysis,"mode":"recorded_replay","official_enabled":False}
    target=cutoff
    run=None
    archived=[]
    if persistent is not None:
        # A changed preseason universe starts a separate provisional run.
        run=replace(season,id=season.id+"_"+season.fingerprint)
        from .backtest import STEP
        cutoff=min(target,persistent.next_tick(run)+STEP*96)
        report=persistent.advance_from_store(run,store,cutoff)
        quote_count=persistent.last_quote_count
        archived=persistent.archives(run.id)
    else:
        quotes=store.championship_input(universe,season.start-timedelta(minutes=7500),cutoff)
        report=replay(quotes,season.start,cutoff,universe,season.policy)
        quote_count=len(quotes)
    tables={}
    for kind in ("day","week","month","season"):
        table=standings(season,report,kind,cutoff)
        if table:
            tables[kind]=plain(asdict(table))
    stats={r.strategy:{"equity":plain(r.final.equity),"return_pct":plain(r.final.return_pct),
                       "trades":r.trade_count if run is not None else len(r.trades),"fees":plain(r.final.fees_paid),
                       "max_drawdown_pct":plain(r.max_drawdown_pct),"coverage":plain(r.valuation_coverage),
                       "win_rate_pct":plain(r.win_rate_pct),"pending":r.pending_at_end,"expired":r.expired}
           for r in report.results}
    result={"status":phase,"season":season.id,"as_of":iso(cutoff),"mode":"recorded_replay",
            "analysis":analysis,"official_enabled":False,"quote_count":quote_count,"standings":tables.get("season",{}).get("standings",[]),
            "tables":tables,"strategies":stats,"input_digest":report.input_digest}
    if run is not None:
        result.update({"mode":"persistent_preseason","run_id":run.id,
                       "status":"catching_up" if cutoff<target else phase,
                       "target_as_of":iso(target),"archived_periods":len(archived),
                       "latest_archives":{kind:next((t for t in reversed(archived) if t["kind"]==kind),None)
                                          for kind in ("day","week","month","season")},
                       "calculation_ms":round((perf_counter()-started)*1000,1),
                       "history_mode":"incremental_summary_receipt_cursor",
                       "receipt_mode":persistent.last_receipt_mode,
                       "receipt_rows_read":persistent.last_receipt_rows})
    return result
