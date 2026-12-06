"""CoinGecko Demo historical chart validation and normalization."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from ..history import HistoryPoint, HistoryResult
from ..watchlist import valid_id
from .client import ProviderError

def validate_demo(request, now):
    if not request.instrument_id.startswith("crypto:") or not valid_id(request.instrument_id.removeprefix("crypto:")):
        raise ValueError("Unsupported CoinGecko instrument")
    if request.currency not in ("SEK", "USD"):
        raise ValueError("Only SEK and USD history currently supported")
    if request.start < now - timedelta(days=365) or request.end > now:
        raise ValueError("Demo history limited to past 365 days")
    if request.interval not in ("hourly", "daily"):
        raise ValueError("Demo history supports hourly or daily requests")
    if request.interval == "hourly" and request.end-request.start > timedelta(days=100):
        raise ValueError("Hourly requests limited to 100 days")

def parse_history(request, payload, fetched_at):
    if not isinstance(payload, dict) or not isinstance(payload.get("prices"), list):
        raise ProviderError("Invalid historical price response")
    points = {}
    for row in payload["prices"]:
        try:
            if not isinstance(row, list) or len(row) != 2 or isinstance(row[0], bool) or isinstance(row[1], bool):
                raise ValueError("Invalid row")
            stamp = datetime.fromtimestamp(float(row[0])/1000, timezone.utc)
            price = Decimal(str(row[1]))
            if not price.is_finite() or price <= 0:
                raise ValueError("Invalid price")
            if request.start <= stamp <= request.end and stamp <= fetched_at:
                if stamp in points and points[stamp] != price:
                    raise ValueError("Conflicting duplicate")
                points[stamp] = price
        except (TypeError, ValueError, ArithmeticError, OverflowError, OSError):
            raise ProviderError("Malformed historical price point") from None
    if not points:
        raise ProviderError("No historical prices in requested range")
    return HistoryResult(request, "coingecko", fetched_at,
                         tuple(HistoryPoint(t, points[t]) for t in sorted(points)))
