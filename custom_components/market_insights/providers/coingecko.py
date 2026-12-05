"""Normalize CoinGecko simple-price responses; transport is injected later."""
from datetime import datetime, timezone
from decimal import Decimal
from ..models import Quote

def parse_quotes(payload: dict, coin_ids: list[str], currency: str, received_at: datetime) -> list[Quote]:
    quotes = []
    for coin_id in coin_ids:
        try:
            row = payload[coin_id]
            quotes.append(Quote(
                instrument_id=f"crypto:{coin_id}",
                currency=currency.upper(),
                price=Decimal(str(row[currency.lower()])),
                observed_at=datetime.fromtimestamp(row["last_updated_at"], timezone.utc),
                received_at=received_at,
                source="coingecko",
            ))
        except (KeyError, TypeError, ValueError, ArithmeticError, OverflowError, OSError):
            continue
    return quotes
