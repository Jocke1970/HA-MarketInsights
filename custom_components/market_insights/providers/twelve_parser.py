"""Normalize timestamped one-minute bar close observations."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from ..models import Quote
from ..const import TWELVE_SYMBOLS

def instrument_id(symbol):
    return "fx:" + symbol.replace("/", ":") if "/" in symbol else "equity:XNAS:" + symbol

def parse_quote(symbol, payload, received):
    currency = TWELVE_SYMBOLS[symbol]
    if payload.get("symbol") != symbol or payload.get("status") == "error":
        raise ValueError("Unexpected symbol or provider error")
    if payload.get("currency") != currency:
        raise ValueError("Unexpected quote currency")
    observed = datetime.fromtimestamp(int(payload["timestamp"]), timezone.utc) + timedelta(minutes=1)
    return Quote(instrument_id(symbol), currency, Decimal(str(payload["close"])), observed, received, "twelve_data")
