"""Calendar-aware, simulation-only championship rules and standings."""
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from zoneinfo import ZoneInfo
import json
from .analysis.signals import STRATEGIES
from .analysis.assessment import MODEL_VERSION
from .portfolio import Policy, VERSION as PORTFOLIO_VERSION, iso
from .backtest import VERSION as REPLAY_VERSION

ZONE = ZoneInfo("Europe/Stockholm")
VERSION = "1.0.0"
STEP = timedelta(minutes=15)

@dataclass(frozen=True)
class Season:
    id: str
    start: datetime
    end: datetime
    universe: tuple[tuple[str,str],...]
    policy: Policy = Policy()
    official: bool = False
    def __post_init__(self):
        if not self.id or self.start.utcoffset() is None or self.end.utcoffset() is None or self.start>=self.end:
            raise ValueError("Invalid season")
        if any(t.minute%15 or t.second or t.microsecond for t in (self.start,self.end)):
            raise ValueError("Season boundaries must be quarter-hour aligned")
        if not self.universe or len({i for i,s in self.universe})!=len(self.universe) or any(not i.startswith("crypto:") or not s for i,s in self.universe):
            raise ValueError("Explicit unique crypto universe required")
        object.__setattr__(self,"universe",tuple(sorted(self.universe)))
    def rules(self):
        return {"id":self.id,"start":iso(self.start),"end":iso(self.end),"official":self.official,
                "timezone":ZONE.key,"currency":"SEK","universe":self.universe,"policy":asdict(self.policy),
                "championship_version":VERSION,"model_version":MODEL_VERSION,
                "portfolio_version":PORTFOLIO_VERSION,"replay_version":REPLAY_VERSION,
                "strategies":[asdict(s) for s in STRATEGIES],"ranking":"period_return_competition_rank",
                "interval_minutes":15}
    @property
    def fingerprint(self):
        return sha256(json.dumps(self.rules(),default=str,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def seasons(universe,policy=None):
    """Provisional preseason begins at the next local midnight after Dec 5."""
    policy=policy or Policy()
    start=datetime(2026,12,6,tzinfo=ZONE)
    boundary=datetime(2027,1,1,tzinfo=ZONE)
    return (Season("preseason_2026",start,boundary,universe,policy),
            Season("season_2027",boundary,datetime(2028,1,1,tzinfo=ZONE),universe,policy,True))

def status(season,now):
    iso(now)
    return "scheduled" if now<season.start else "active" if now<season.end else "ended"

@dataclass(frozen=True)
class Period:
    kind: str
    start: datetime
    end: datetime
    complete: bool

def period(season,kind,now):
    """Return current (or final) clipped local calendar period."""
    iso(now)
    if now<season.start:
        return None
    local=min(now.astimezone(timezone.utc),season.end.astimezone(timezone.utc)-timedelta(microseconds=1)).astimezone(ZONE)
    day=local.replace(hour=0,minute=0,second=0,microsecond=0)
    if kind=="day":
        a,b=day,day+timedelta(days=1)
    elif kind=="week":
        a=day-timedelta(days=day.weekday())
        b=a+timedelta(days=7)
    elif kind=="month":
        a=day.replace(day=1)
        b=a.replace(year=a.year+(a.month==12),month=a.month%12+1)
    elif kind=="season":
        a,b=season.start,season.end
    else:
        raise ValueError("Unsupported period")
    a,b=max(a,season.start),min(b,season.end)
    return Period(kind,a,b,now>=b)

@dataclass(frozen=True)
class Standing:
    strategy: str
    rank: int | None
    return_pct: Decimal | None
    equity: Decimal | None
    status: str

@dataclass(frozen=True)
class Table:
    kind: str
    start: str
    end: str
    as_of: str
    complete: bool
    comparable: bool
    standings: tuple[Standing,...]

def standings(season,report,kind,now):
    """Use exact common snapshot boundaries; never rank an incomplete field."""
    iso(now)
    if (report.start!=iso(season.start) or report.universe!=season.universe or
        report.policy!=season.policy or report.version!=REPLAY_VERSION):
        raise ValueError("Replay does not match season rules")
    if datetime.fromisoformat(report.end)>season.end:
        raise ValueError("Replay beyond season")
    w=period(season,kind,now)
    if w is None:
        return None
    cutoff=min(now,w.end,datetime.fromisoformat(report.end))
    cutoff=cutoff.astimezone(timezone.utc)
    cutoff=cutoff.replace(minute=cutoff.minute//15*15,second=0,microsecond=0)
    if cutoff<w.start:
        return None
    expected={s.id:s.version for s in STRATEGIES}
    if len(report.results)!=len(expected) or {r.strategy:r.strategy_version for r in report.results}!=expected:
        raise ValueError("Strategy field does not match rules")
    return _rank_table(report,w,cutoff,w.complete and cutoff==w.end)

def completed_standings(season,report,kind,end):
    """Use the period immediately before an exact closing boundary."""
    iso(end)
    w=period(season,kind,end-timedelta(microseconds=1))
    if w is None or end!=w.end or end>datetime.fromisoformat(report.end):
        raise ValueError("Invalid completed period")
    if (report.start!=iso(season.start) or report.universe!=season.universe
        or report.policy!=season.policy or report.version!=REPLAY_VERSION
        or datetime.fromisoformat(report.end)>season.end):
        raise ValueError("Replay does not match season rules")
    expected={s.id:s.version for s in STRATEGIES}
    if len(report.results)!=len(expected) or {r.strategy:r.strategy_version for r in report.results}!=expected:
        raise ValueError("Strategy field does not match rules")
    return _rank_table(report,w,end,True)

def _rank_table(report,w,cutoff,complete):
    rows=[]
    for r in report.results:
        points={s.at:s.equity for s in r.snapshots}
        a,b=points.get(iso(w.start)),points.get(iso(cutoff))
        valid=a is not None and b is not None and a>0
        rows.append(Standing(r.strategy,None,(b/a-1)*100 if valid else None,b,"ready" if valid else "missing_valuation"))
    comparable=all(r.return_pct is not None for r in rows)
    rows.sort(key=lambda r:(r.return_pct is None,-r.return_pct if r.return_pct is not None else Decimal(0),r.strategy))
    if comparable:
        previous=None
        rank=0
        ranked=[]
        for i,r in enumerate(rows,1):
            if r.return_pct!=previous:
                rank=i
            ranked.append(Standing(r.strategy,rank,r.return_pct,r.equity,r.status))
            previous=r.return_pct
        rows=ranked
    return Table(w.kind,iso(w.start),iso(w.end),iso(cutoff),complete,comparable,tuple(rows))

def podium(table):
    return tuple(r for r in table.standings if r.rank is not None and r.rank<=3) if table and table.complete and table.comparable else ()

def leader_change(previous,current):
    """Compare leader sets, preserving ties; unknown fields are not changes."""
    if not previous or not current or not previous.comparable or not current.comparable:
        return None
    if previous.kind!=current.kind or previous.start!=current.start or previous.end!=current.end or previous.as_of>=current.as_of:
        return None
    before=tuple(sorted(r.strategy for r in previous.standings if r.rank==1))
    after=tuple(sorted(r.strategy for r in current.standings if r.rank==1))
    return (before,after) if before!=after else None
