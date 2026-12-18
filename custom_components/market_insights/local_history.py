"""Read-only chart projection of the persistent live quote ledger.

These samples are for charts only. Receipt identities, analysis, backtests
and Championship decisions are never modified by a history request.
"""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from math import isfinite
from pathlib import Path
import sqlite3

from .const import CONF_TWELVE_KEY, TWELVE_SYMBOLS
from .providers.twelve_parser import instrument_id
from .stock_watchlist import active_symbols
from .storage import utc_iso

PERIODS = (24, 168, 720, 8760)
MAX_ROWS = 60_000


def enabled_series(coins, options):
    """Only native currency and primary sources of enabled ledger instruments."""
    series = {("crypto:" + coin, "SEK"): "coingecko" for coin in coins}
    if options.get(CONF_TWELVE_KEY, "").strip():
        for symbol in active_symbols(options):
            series[(instrument_id(symbol), TWELVE_SYMBOLS.get(symbol, "USD"))] = "twelve_data"
    return series


def read_local_history(path, instrument, currency, source, hours, now):
    """Return real points, not reconstructed bars.

    Retain native observations through 7 days; over longer ranges select
    the last actually observed quote per UTC hour. This bounded chart
    projection does not claim exchange closes or contiguous coverage.
    """
    if type(hours) is not int or hours not in PERIODS or now.utcoffset() is None:
        raise ValueError("Invalid history range")
    end = now.astimezone(timezone.utc)
    start = end - timedelta(hours=hours)
    hourly = hours > 168
    points = []
    first = last = None
    count = 0
    last_bucket = None
    # Mode=ro cannot create a missing database or mutate the quote ledger.
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute(
            "SELECT observed,received,price FROM quotes "
            "WHERE instrument=? AND currency=? AND source=? "
            "AND observed>=? AND observed<=? AND received<=? "
            "ORDER BY observed LIMIT ?",
            (instrument, currency, source, utc_iso(start), utc_iso(end), utc_iso(end), MAX_ROWS + 1),
        )
        for observed, received, raw in rows:
            count += 1
            if count > MAX_ROWS:
                raise ValueError("History row limit exceeded")
            t = datetime.fromisoformat(observed)
            receipt = datetime.fromisoformat(received)
            value = float(raw)
            if (t.utcoffset() is None or receipt.utcoffset() is None
                    or not start <= t <= receipt <= end or not isfinite(value) or value <= 0):
                raise ValueError("Invalid stored observation")
            point = {"t": t.isoformat(), "v": value, "received_at": receipt.isoformat()}
            first = first or point["t"]
            last = point["t"]
            bucket = t.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
            if hourly and bucket == last_bucket:
                points[-1] = point
            else:
                points.append(point)
            last_bucket = bucket
    return {
        "schema": 1, "instrument_id": instrument, "currency": currency,
        "source": source, "storage": "quote_ledger", "hours": hours,
        "start": start.isoformat(), "end": end.isoformat(),
        "resolution": "last_per_utc_hour" if hourly else "observed",
        "sample_count": count, "point_count": len(points),
        "first_observed_at": first, "last_observed_at": last,
        "points": points,
    }
