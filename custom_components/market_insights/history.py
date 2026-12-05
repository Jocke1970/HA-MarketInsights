"""Historical market samples, deliberately separate from live Quote evidence."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Protocol

@dataclass(frozen=True)
class HistoryRequest:
    instrument_id: str
    currency: str
    start: datetime
    end: datetime
    interval: str

    def __post_init__(self):
        if not self.instrument_id or len(self.currency) != 3 or not self.currency.isascii() or not self.currency.isalpha() or not self.currency.isupper():
            raise ValueError("Invalid instrument or currency")
        if any(t.utcoffset() is None for t in (self.start, self.end)) or self.start >= self.end:
            raise ValueError("Invalid aware time range")
        if self.interval not in ("5m", "15m", "hourly", "daily"):
            raise ValueError("Unsupported interval")

@dataclass(frozen=True)
class HistoryPoint:
    observed_at: datetime
    price: Decimal

@dataclass(frozen=True)
class HistoryResult:
    request: HistoryRequest
    source: str
    fetched_at: datetime
    points: tuple[HistoryPoint, ...]
    # Requested resolution is not proof of actual contiguous coverage.
    @property
    def coverage(self):
        return (self.points[0].observed_at, self.points[-1].observed_at) if self.points else None

class HistoricalProvider(Protocol):
    async def fetch_history(self, request: HistoryRequest) -> HistoryResult: ...
