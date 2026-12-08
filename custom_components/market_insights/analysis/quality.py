"""Read-only diagnostics for completed UTC crypto buckets.
Never repair, interpolate or modify competition inputs.
"""
from datetime import datetime, timedelta, timezone

def window_quality(quotes, as_of, interval_minutes=15, window=96):
    if as_of.utcoffset() is None or interval_minutes<1 or window<1:
        raise ValueError("Invalid quality window")
    step=interval_minutes*60
    end=int(as_of.timestamp())//step
    start=end-window
    eligible=[q for q in quotes if q.received_at<=as_of and q.observed_at.timestamp()<end*step]
    buckets={int(q.observed_at.timestamp())//step for q in eligible}
    present={k for k in buckets if start<=k<end}
    missing=[k for k in range(start,end) if k not in present]
    first=min(buckets,default=end)
    gaps=[k for k in missing if k>=first]
    contiguous=0
    for k in range(end-1,start-1,-1):
        if k not in present:
            break
        contiguous+=1
    latest=max(eligible,key=lambda q:(q.observed_at,q.received_at),default=None)
    def stamp(k):
        return datetime.fromtimestamp(k*step,timezone.utc).isoformat()
    recovery=datetime.fromtimestamp((gaps[-1]+1+window)*step,timezone.utc) if gaps else None
    return {"recovery_not_before":recovery.isoformat() if recovery else None,
            "recovery_remaining_buckets":window-contiguous if gaps else None,
            "window_buckets":window,"observed_buckets":len(present),
            "coverage":len(present)/window,"contiguous_buckets":contiguous,
            "missing_buckets":len(missing),"internal_or_trailing_gaps":len(gaps),
            "unobserved_prefix_buckets":len(missing)-len(gaps),
            "last_gap_end":stamp(gaps[-1]+1) if gaps else None,
            "latest_observed_at":latest.observed_at.isoformat() if latest else None,
            "latest_received_at":latest.received_at.isoformat() if latest else None,
            "latest_age_seconds":round((as_of-latest.observed_at).total_seconds(),1) if latest else None,
            "window_end":stamp(end),"latest_bucket_present":end-1 in present,
            "status":"complete" if not missing else "data_gaps" if gaps else "warming_up"}
