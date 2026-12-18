"""Read-only chart projections; no modification of the decision ledger."""
from bisect import bisect_right
from contextlib import closing
from datetime import datetime, timedelta, timezone
from math import ceil, floor, isfinite
from pathlib import Path
import sqlite3

from .const import CONF_TWELVE_KEY, TWELVE_SYMBOLS
from .providers.twelve_parser import instrument_id
from .stock_watchlist import active_symbols
from .storage import utc_iso

PERIODS = (24, 168, 720, 8760)
MAX_ROWS = 60_000
FX_MAX_AGE = timedelta(minutes=60)


def enabled_series(coins, options):
    series = {("crypto:" + coin, currency): "coingecko" for coin in coins for currency in ("SEK", "USD")}
    if options.get(CONF_TWELVE_KEY, "").strip():
        symbols = active_symbols(options)
        for symbol in symbols:
            series[(instrument_id(symbol), TWELVE_SYMBOLS.get(symbol, "USD"))] = "twelve_data"
            if "/" not in symbol and "USD/SEK" in symbols:
                series[(instrument_id(symbol), "SEK")] = "twelve_data"
    return series


def _rows(db, instrument, currency, source, start, end):
    rows = db.execute(
        "SELECT observed,received,price FROM quotes WHERE instrument=? AND currency=? AND source=? "
        "AND observed>=? AND observed<=? AND received<=? ORDER BY observed LIMIT ?",
        (instrument, currency, source, utc_iso(start), utc_iso(end), utc_iso(end), MAX_ROWS + 1),
    )
    for count, (observed, received, raw) in enumerate(rows, 1):
        if count > MAX_ROWS:
            raise ValueError("History row limit exceeded")
        t, receipt, value = datetime.fromisoformat(observed), datetime.fromisoformat(received), float(raw)
        if (t.utcoffset() is None or receipt.utcoffset() is None
                or not start <= t <= receipt <= end or not isfinite(value) or value <= 0):
            raise ValueError("Invalid stored observation")
        yield t, receipt, value


def read_local_history(path, instrument, currency, source, hours, now, interval_minutes=None):
    """Use actual observations; equity SEK requires causal, bounded FX evidence."""
    if type(hours) is not int or hours not in PERIODS or now.utcoffset() is None:
        raise ValueError("Invalid history range")
    end = now.astimezone(timezone.utc)
    start = end - timedelta(hours=hours)
    hourly = hours > 168
    converted = instrument.startswith("equity:XNAS:") and source == "twelve_data" and currency == "SEK"
    chart_currency = instrument.startswith("crypto:") and currency == "USD" and source == "coingecko"
    points, buckets = [], set()
    first = last = last_bucket = None
    count = input_count = 0
    interval = interval_minutes * 60 if isinstance(interval_minutes, (float, int)) and 0 < interval_minutes <= 120 else None
    # Count completed UTC-aligned buckets, based on the CURRENT configured cadence.
    expected_start = ceil(start.timestamp() / interval) if interval else 0
    expected_end = floor(end.timestamp() / interval) if interval else 0
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute("BEGIN")
        fx = list(_rows(db, "fx:USD:SEK", "SEK", "twelve_data", start - FX_MAX_AGE, end)) if converted else []
        fx_times = [r[0] for r in fx]
        for t, receipt, value in _rows(db, instrument, "USD" if converted else currency, source, start, end):
            input_count += 1
            point = {"t": t.isoformat(), "v": value, "received_at": receipt.isoformat()}
            if converted:
                i = bisect_right(fx_times, t) - 1
                while i >= 0 and t - fx[i][0] <= FX_MAX_AGE:
                    fx_at, fx_receipt, rate = fx[i]
                    if fx_receipt <= receipt:
                        break
                    i -= 1
                else:
                    continue
                converted_value = value * rate
                if not isfinite(converted_value):
                    raise ValueError("Invalid conversion")
                point.update(v=converted_value, native_v=value, fx_rate=rate,
                             fx_observed_at=fx_at.isoformat(), fx_received_at=fx_receipt.isoformat())
            count += 1
            first = first or point["t"]
            last = point["t"]
            if interval and instrument.startswith("crypto:"):
                sample_bucket = floor(t.timestamp() / interval)
                if expected_start <= sample_bucket < expected_end:
                    buckets.add(sample_bucket)
            bucket = t.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
            if hourly and bucket == last_bucket:
                points[-1] = point
            else:
                points.append(point)
            last_bucket = bucket
    result = {
        "schema": 1, "instrument_id": instrument, "currency": currency,
        "source": source, "storage": "chart_currency" if chart_currency else "quote_ledger", "hours": hours,
        "start": start.isoformat(), "end": end.isoformat(),
        "resolution": "last_per_utc_hour" if hourly else "observed",
        "sample_count": count, "point_count": len(points),
        "first_observed_at": first, "last_observed_at": last,
        "points": points,
    }
    if converted:
        result["conversion"] = {"method": "prior_observed_fx", "pair": "USD/SEK", "native_currency": "USD",
                                "max_age_minutes": 60, "input_count": input_count, "matched_count": count}
    if interval and instrument.startswith("crypto:"):
        result["coverage"] = {"basis": "utc_completed_buckets_current_cadence", "interval_minutes": interval_minutes,
                              "expected": max(0, expected_end - expected_start), "observed": len(buckets)}
    return result
