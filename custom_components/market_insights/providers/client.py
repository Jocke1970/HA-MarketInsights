"""Read-only CoinGecko transport, independent of Home Assistant."""
import json
from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from .coingecko import parse_quotes

class ProviderError(Exception):
    pass

class CoinGeckoClient:
    def __init__(self, api_key: str, opener=urlopen):
        if not api_key.strip():
            raise ValueError("Demo API key required")
        self._key = api_key.strip()
        self._opener = opener

    def fetch(self, ids: list[str], currency: str = "SEK"):
        if not ids or len(ids) > 100:
            raise ValueError("Request must contain 1–100 coin IDs")
        query = urlencode({"ids": ",".join(ids), "vs_currencies": currency.lower(), "include_last_updated_at": "true"})
        request = Request("https://api.coingecko.com/api/v3/simple/price?" + query,
                          headers={"x-cg-demo-api-key": self._key, "Accept": "application/json"})
        try:
            with self._opener(request, timeout=15) as response:
                payload = json.load(response, parse_float=Decimal)
        except HTTPError as exc:
            raise ProviderError(f"CoinGecko HTTP {exc.code}") from None
        except (URLError, OSError, ValueError) as exc:
            raise ProviderError("CoinGecko request or decoding failed") from None
        if not isinstance(payload, dict):
            raise ProviderError("Unexpected response")
        quotes = parse_quotes(payload, ids, currency, datetime.now(timezone.utc))
        if not quotes:
            raise ProviderError("No valid quotes returned")
        return quotes
