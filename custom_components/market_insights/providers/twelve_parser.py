"""Normalize timestamped one-minute bar close observations."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from ..models import Quote
from ..const import TWELVE_SYMBOLS

def instrument_id(symbol):
    return "fx:" + symbol.replace("/", ":") if "/" in symbol else "equity:XNAS:" + symbol

def parse_quote(symbol, payload, received, *, watch_stock=False, expected_mic=None):
    if watch_stock:
        from ..stock_watchlist import valid_symbol,NASDAQ_MICS
        if not valid_symbol(symbol) or payload.get("mic_code") not in NASDAQ_MICS or (expected_mic is not None and payload.get("mic_code")!=expected_mic):
            raise ValueError("Expected NASDAQ equity")
    currency = "USD" if watch_stock else TWELVE_SYMBOLS[symbol]
    if payload.get("symbol") != symbol or payload.get("status") == "error":
        raise ValueError("Unexpected symbol or provider error")
    if "/" in symbol:
        # Exact pair identity is checked above; some FX responses omit currency.
        declared = payload.get("currency")
        if declared is not None and declared != currency:
            raise ValueError("Unexpected FX quote currency")
    elif payload.get("currency") != currency:
        raise ValueError("Unexpected quote currency")
    observed = datetime.fromtimestamp(int(payload["timestamp"]), timezone.utc) + timedelta(minutes=1)
    return Quote(instrument_id(symbol), currency, Decimal(str(payload["close"])), observed, received, "twelve_data")
