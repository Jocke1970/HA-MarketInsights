"""Frozen 2027 rule candidate and read-only launch readiness.

No runtime activation switch is provided in b18.
"""
from datetime import datetime,timezone,timedelta
from dataclasses import asdict,replace
from decimal import Decimal
from hashlib import sha1,sha256
from pathlib import Path
import json
from .championship import Season,ZONE,VERSION as CHAMPIONSHIP_VERSION,status
from .portfolio import Policy,VERSION as PORTFOLIO_VERSION,iso
from .backtest import VERSION as REPLAY_VERSION,STEP,TTL
from .analysis.signals import STRATEGIES
from .analysis.assessment import MODEL_VERSION,WINDOW,INTERVAL

ROOT=Path(__file__).parent
MANIFEST=ROOT/"championship_2027.json"
OFFICIAL_ENABLED=False
START=datetime(2027,1,1,tzinfo=ZONE)
END=datetime(2028,1,1,tzinfo=ZONE)
UNIVERSE=tuple((f"crypto:{c}","coingecko") for c in ("bitcoin","cardano","ethereum","ripple","solana"))
EXPECTED_FILES=frozenset(["analysis/signals.py","analysis/assessment.py","analysis/series.py","analysis/engine.py","analysis/indicators.py","portfolio.py","backtest.py","championship.py","championship_incremental.py","championship_summary.py","models.py","providers/coingecko.py"])

def canonical(value):
    return json.dumps(value,default=str,sort_keys=True,separators=(",",":"),allow_nan=False)

def git_blob(path):
    raw=path.read_bytes()
    return sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def validate_candidate(root=ROOT):
    data=json.loads((root/MANIFEST.name).read_text(encoding="utf-8"))
    expected={"schema":1,"release_candidate":"2027.1.0","season":"season_2027",
              "timezone":ZONE.key,"start":START.isoformat(),"end":END.isoformat(),
              "currency":"SEK","universe":[list(k) for k in UNIVERSE],
              "policy":{k:str(v) for k,v in asdict(Policy()).items()},
              "strategies":[asdict(s) for s in STRATEGIES],
              "versions":{"championship":CHAMPIONSHIP_VERSION,"model":MODEL_VERSION,
                          "portfolio":PORTFOLIO_VERSION,"replay":REPLAY_VERSION},
              "data_policy":{"interval_minutes":INTERVAL,"contiguous_buckets":WINDOW,
                             "history_buckets":500,"quote_max_age_minutes":30,
                             "intent_ttl_minutes":int(TTL.total_seconds()/60),
                             "ranking":"period_return_competition_rank","simulation_only":True}}
    if {k:v for k,v in data.items() if k!="source_git_blobs"}!=expected:
        raise ValueError("Frozen 2027 rules do not match engine")
    sources=data["source_git_blobs"]
    if not isinstance(sources,dict) or set(sources)!=EXPECTED_FILES:
        raise ValueError("Incomplete frozen source set")
    for name,digest in sources.items():
        if git_blob(root/name)!=digest:
            raise ValueError("Frozen source changed: "+name)
    policy=Policy(**{k:Decimal(v) for k,v in data["policy"].items()})
    season=Season(data["season"],START,END,UNIVERSE,policy,True)
    return season,sha256(canonical(data).encode()).hexdigest()

def readiness(now,coins,poll_minutes,analysis=None,*,candidate=None,manifest_error=False,storage_ready=False):
    """Report blockers and data quality; never authorize or execute a season."""
    iso(now)
    blockers=["explicit_activation_required","ha_acceptance_required"]
    if manifest_error or candidate is None:
        blockers.append("rules_or_source_validation_failed")
    if not storage_ready:
        blockers.append("persistent_storage_unavailable")
    configured=set(coins)
    required={i.removeprefix("crypto:") for i,s in UNIVERSE}
    missing=sorted(required-configured)
    extra=sorted(configured-required)
    if missing or extra:
        blockers.append("competition_universe_mismatch")
    if poll_minutes!=15:
        blockers.append("poll_interval_not_15_minutes")
    quality={}
    analysis=analysis or {}
    for coin in sorted(required):
        a=analysis.get("crypto:"+coin,{})
        q=a.get("quality",{})
        quality[coin]={"status":a.get("status","unknown"),
                       "contiguous_buckets":q.get("contiguous_buckets"),
                       "required_buckets":96,
                       "latest_observed_at":q.get("latest_observed_at")}
    # This is present-time evidence, not a promise of readiness at launch.
    data_ready=all(q["status"]=="ready" and q["contiguous_buckets"]==96 for q in quality.values())
    if not data_ready:
        blockers.append("current_data_not_ready")
    return {"season":"season_2027","official_enabled":False,"activation":"locked",
            "calendar_status":"scheduled" if now<START else "active" if now<END else "ended",
            "start":iso(START),"end":iso(END),"timezone":ZONE.key,
            "rules_fingerprint":candidate[0].fingerprint if candidate else None,
            "manifest_digest":candidate[1] if candidate else None,
            "rules_valid":candidate is not None and not manifest_error,
            "required_coins":sorted(required),"missing_coins":missing,"extra_coins":extra,
            "poll_interval_minutes":poll_minutes,"data_ready_now":data_ready,
            "quality":quality,"blockers":blockers,
            "checked_at":iso(now)}

def rehearsal_season(candidate):
    """Same calendar/policy, different ID and explicitly non-official."""
    season,_=candidate
    if not season.official or season.id!="season_2027" or season.start!=START or season.end!=END:
        raise ValueError("Invalid official rule candidate")
    return replace(season,id="rehearsal_2027_"+season.fingerprint,official=False)

def rehearse(directory,ledger,now,*,candidate=None):
    """Offline/test harness only. Never called by HA scheduling."""
    from .championship_state import IncrementalChampionshipStore
    iso(now)
    candidate=candidate or validate_candidate()
    season=rehearsal_season(candidate)
    if now<=season.start:
        return None
    cutoff=min(now,season.end).astimezone(timezone.utc)
    cutoff=cutoff.replace(minute=cutoff.minute//15*15,second=0,microsecond=0)
    if cutoff<=season.start:
        return None
    store=IncrementalChampionshipStore(Path(directory)/"championship_rehearsal")
    cutoff=min(cutoff,store.next_tick(season)+STEP*96)
    return store.advance_from_store(season,ledger,cutoff)
