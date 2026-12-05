"""Provider-independent market data."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

@dataclass(frozen=True)
class Quote:
    instrument_id: str
    currency: str
    price: Decimal
    observed_at: datetime
    received_at: datetime
    source: str

    def __post_init__(self):
        if not self.instrument_id or not self.source:
            raise ValueError("Missing identity")
        if len(self.currency) != 3 or not self.currency.isascii() or not self.currency.isalpha() or not self.currency.isupper():
            raise ValueError("Invalid currency")
        if not self.price.is_finite() or self.price <= 0:
            raise ValueError("Invalid price")
        if any(t.utcoffset() is None for t in (self.observed_at, self.received_at)):
            raise ValueError("Timezone-aware timestamps required")
        if self.observed_at > self.received_at:
            raise ValueError("Future quote")

    def is_fresh(self, now: datetime, max_age: timedelta) -> bool:
        if now.utcoffset() is None or max_age < timedelta(0):
            raise ValueError("Invalid freshness inputs")
        return self.received_at <= now and timedelta(0) <= now - self.observed_at <= max_age
