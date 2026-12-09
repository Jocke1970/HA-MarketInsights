"""Read-only, bounded curve projection of committed simulated valuations."""
from contextlib import closing
from datetime import datetime,timezone,timedelta
from decimal import Decimal
from pathlib import Path
import sqlite3
from .analysis.signals import STRATEGIES
from .championship import period
from .championship_store import encode
from .championship_state import unpack
from .portfolio import iso
from .backtest import STEP

MAX_POINTS=31*96+1
IDS=tuple(s.id for s in STRATEGIES)

def _point(event,at):
    if event["at"]!=at or set(event["snapshots"])!=set(IDS):
        raise ValueError("Invalid valuation projection")
    values=[]
    for strategy in IDS:
        point=event["snapshots"][strategy]
        if point["at"]!=at:
            raise ValueError("Invalid valuation time")
        equity=point["equity"]
        if equity is None:
            values.append(None)
        else:
            d=Decimal(equity)
            if not d.is_finite() or d<0:
                raise ValueError("Invalid equity")
            values.append(str(d))
    return {"at":at,"equity":values}

def read_curve(path,season,kind,as_of):
    """Read one calendar window of an existing run, no writes or replay.

    At normal cutoffs exclude the provisional terminal mark, even if a newer
    collection has since committed it. At season end include only a sealed mark.
    """
    iso(as_of)
    as_of=as_of.astimezone(timezone.utc)
    if season.official or as_of<=season.start or as_of>season.end or as_of.minute%15 or as_of.second or as_of.microsecond:
        raise ValueError("Invalid curve cutoff")
    window=period(season,kind,as_of)
    start=window.start.astimezone(timezone.utc)
    if (as_of-start)//STEP+1>MAX_POINTS:
        raise ValueError("Curve window exceeds limit")
    rows=[]
    sealed=False
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as db,db:
        db.execute("BEGIN")
        run=db.execute("SELECT fingerprint,rules,next_tick FROM runs WHERE season=?",(season.id,)).fetchone()
        if run is None or run[0]!=season.fingerprint or run[1]!=encode(season.rules()) or datetime.fromisoformat(run[2])<as_of:
            raise ValueError("Curve run unavailable or changed")
        expected=start
        for at,payload,digest,linked,evidence in db.execute(
            "SELECT i.at,p.payload,p.digest,p.evidence_digest,i.digest FROM intervals i "
            "LEFT JOIN result_projection p ON i.season=p.season AND i.at=p.at "
            "WHERE i.season=? AND i.at>=? AND i.at<? ORDER BY i.at",
            (season.id,iso(start),iso(as_of))):
            if at!=iso(expected) or payload is None or linked!=evidence:
                raise ValueError("Missing or corrupt valuation projection")
            rows.append(_point(unpack(payload,digest),at))
            expected+=STEP
        if expected!=as_of:
            raise ValueError("Missing committed valuation interval")
        if as_of==season.end:
            terminal=db.execute("SELECT payload,digest FROM terminal WHERE season=?",(season.id,)).fetchone()
            if terminal is None:
                raise ValueError("Missing sealed terminal valuation")
            rows.append(_point(unpack(*terminal),iso(as_of)))
            sealed=True
    count=len(rows)
    coverage={key:sum(row["equity"][i] is not None for row in rows) for i,key in enumerate(IDS)}
    return {"schema":1,"run_id":season.id,"period":kind,"currency":"SEK",
            "source":"committed_valuations","official":False,"start":iso(start),
            "report_as_of":iso(as_of),"last_committed_at":rows[-1]["at"] if rows else None,
            "interval_minutes":15,"sealed":sealed,"strategy_ids":list(IDS),
            "point_count":count,"valid_points":coverage,"points":rows}
