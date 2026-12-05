"""Build fixed UTC buckets using only observations available at decision time."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from ..models import Quote

@dataclass(frozen=True)
class PriceSeries:
    closes: tuple[float, ...]
    timestamps: tuple[datetime, ...]
    missing_buckets: int
    interval_minutes: int

def build_series(quotes, as_of, interval_minutes=15, max_buckets=500):
    if as_of.utcoffset() is None or interval_minutes < 1 or max_buckets < 1:
        raise ValueError("Invalid series configuration")
    step = interval_minutes*60
    boundary = int(as_of.timestamp())//step*step
    start = boundary-max_buckets*step
    eligible = [q for q in quotes if q.received_at <= as_of and start <= q.observed_at.timestamp() < boundary]
    identities = {(q.instrument_id,q.currency,q.source) for q in eligible}
    if len(identities)>1:
        raise ValueError("Mixed instrument, currency or source")
    buckets = {}
    for q in sorted(eligible,key=lambda q:(q.observed_at,q.received_at)):
        bucket = int(q.observed_at.timestamp())//step*step
        buckets[bucket] = q
    # Analyze only the most recent contiguous run of completed buckets.
    cursor = boundary-step
    contiguous = []
    while cursor in buckets:
        contiguous.append(cursor)
        cursor -= step
    contiguous.reverse()
    if buckets:
        missing = (boundary-min(buckets))//step-len(buckets)
    else:
        missing = 0
    return PriceSeries(tuple(float(buckets[k].price) for k in contiguous),
                       tuple(datetime.fromtimestamp(k+step,timezone.utc) for k in contiguous),
                       missing,interval_minutes)
