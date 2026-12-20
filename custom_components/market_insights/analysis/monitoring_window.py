"""Experimental, read-only crypto monitoring window.

Selection only: never an execution input or replacement for the frozen
Championship series. A missing interval is not a fabricated observation.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

INTERVAL = 15
WINDOW = 96
MAX_WINDOW = 120  # 30 hours at 15-minute cadence.
MAX_CONSECUTIVE_GAPS = 4  # Provisional guard: at most one hour unobserved.
PROFILE = "crypto-monitor-window-0.2.0"


@dataclass(frozen=True)
class MonitoringWindow:
    profile: str
    status: str
    points: tuple  # Real Quote instances, ascending by observation bucket.
    missing_buckets: tuple[datetime, ...]
    window_start: datetime
    window_end: datetime
    contiguous_buckets: int
    max_gap: int

    @property
    def coverage(self):
        return len(self.points) / self.window_buckets

    @property
    def window_buckets(self):
        return int((self.window_end - self.window_start).total_seconds()) // (INTERVAL * 60)


def select_window(quotes, as_of):
    """Choose one real, known close per completed UTC bucket.

    Use the most recent 96 real completed buckets within a 120-bucket limit.
    Expand only as needed. Too few observations, more than four consecutive
    missing buckets, or a stale/absent latest completed quote fail closed.
    """
    if as_of.utcoffset() is None:
        raise ValueError("Timezone-aware decision time required")
    step = INTERVAL * 60
    end = int(as_of.timestamp()) // step
    limit = end - MAX_WINDOW
    eligible = [q for q in quotes if q.received_at <= as_of
                and q.observed_at.timestamp() < end * step]
    identities = {(q.instrument_id, q.currency, q.source) for q in eligible}
    if len(identities) > 1 or any(not i.startswith("crypto:") or c != "SEK"
                                   for i, c, _ in identities):
        raise ValueError("Expected one native SEK crypto series")
    buckets = {}
    for q in sorted(eligible, key=lambda q: (q.observed_at, q.received_at)):
        k = int(q.observed_at.timestamp()) // step
        buckets[k] = q
    def stamp(k):
        return datetime.fromtimestamp(k * step, timezone.utc)
    selected = sorted(k for k in buckets if limit <= k < end)[-WINDOW:]
    # Full target: measure from the oldest selected bucket. Otherwise retain
    # the whole bounded search interval to make the shortfall explicit.
    start = selected[0] if len(selected) == WINDOW else limit
    points = tuple(buckets[k] for k in selected)
    missing = tuple(k for k in range(start, end) if k not in buckets)
    consecutive = longest = 0
    for k in range(start, end):
        consecutive = 0 if k in buckets else consecutive + 1
        longest = max(longest, consecutive)
    contiguous = 0
    for k in range(end - 1, start - 1, -1):
        if k not in buckets:
            break
        contiguous += 1
    latest = buckets.get(end - 1)
    if not eligible:
        status = "warming_up"
    elif latest is None or not latest.is_fresh(as_of, timedelta(minutes=30)):
        status = "stale_or_missing_latest"
    elif len(points) < WINDOW and min(buckets) > end - WINDOW:
        status = "warming_up"
    elif len(points) < WINDOW or longest > MAX_CONSECUTIVE_GAPS:
        status = "insufficient_coverage"
    else:
        status = "degraded" if missing else "ready"
    return MonitoringWindow(PROFILE, status, points, tuple(map(stamp, missing)),
                            stamp(start), stamp(end), contiguous, longest)
