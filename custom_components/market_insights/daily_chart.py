"""Cache-only chart projection of completed exchange-date observations."""
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from .const import CONF_TWELVE_KEY
from .market_registry import MARKETS, enabled_international, index_listing, twelve_listing
from .providers.yahoo_parser import INDICES
from .providers.easy_stock_equity import positive
from .stock_watchlist import active_symbols, normalize_stocks


def enabled_daily_series(options):
    result = {}
    if options.get(CONF_TWELVE_KEY, "").strip() and options.get("equity_mode") == "hybrid":
        watch = normalize_stocks(options.get("stock_watchlist", []))
        for symbol in active_symbols(options):
            if "/" not in symbol:
                listing = twelve_listing(symbol, watch.get(symbol))
                result[(listing.instrument_id, "USD")] = listing
    if options.get("index_source") == "easy_stock":
        for symbol in options.get("index_symbols", list(INDICES)):
            if symbol in INDICES:
                listing = index_listing(symbol)
                result[(listing.instrument_id, "pts")] = listing
    for listing in enabled_international(options):
        result[(listing.instrument_id, listing.currency)] = listing
    return result


def project_daily(listing, currency, rows, hours, now):
    if hours not in (720, 8760) or now.utcoffset() is None or not isinstance(rows, list) or len(rows) > 2000:
        raise ValueError("Invalid daily cache or range")
    end = now.astimezone(ZoneInfo(MARKETS[listing.market_id].timezone)).date()
    start = end - timedelta(days=hours // 24)
    dates = {}
    for row in rows:
        if not isinstance(row, (tuple, list)) or len(row) != 2 or not isinstance(row[0], str):
            raise ValueError("Invalid daily row")
        day = date.fromisoformat(row[0])
        if row[0] != day.isoformat():
            raise ValueError("Invalid exchange date")
        if not start <= day < end:
            continue
        if day.weekday() >= 5:
            raise ValueError("Unexpected weekend observation")
        price = positive(row[1])
        if day in dates and dates[day] != price:
            raise ValueError("Conflicting daily observations")
        dates[day] = price
    points = [{"date": d.isoformat(), "close": dates[d]} for d in sorted(dates)]
    expected = sum((start + timedelta(days=n)).weekday() < 5 for n in range(hours // 24))
    return {"schema": 1, "instrument_id": listing.instrument_id, "currency": currency,
            "reference_currency": listing.currency, "source": "easy_stock", "storage": "daily_cache",
            "resolution": "exchange_daily", "hours": hours, "start_date": start.isoformat(),
            "end_date_exclusive": end.isoformat(), "points": points, "point_count": len(points),
            "identity_status": "unverified_exchange_and_type", "adjustment_status": "unknown",
            "coverage": {"basis": "reference_weekdays_not_exchange_calendar", "expected": expected,
                         "observed": len(points)}}
