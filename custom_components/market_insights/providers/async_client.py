"""CoinGecko transport using the shared HA HTTP session."""
import asyncio
import json
from datetime import datetime, timezone
from decimal import Decimal
import aiohttp
from .client import ProviderError
from .coingecko import parse_quotes

class AuthenticationError(ProviderError):
    """API credentials rejected."""

class AsyncCoinGeckoClient:
    def __init__(self, session, api_key):
        self.session = session
        self.key = api_key.strip()
        if not self.key:
            raise ValueError("Demo API key required")

    async def fetch(self, ids, currency="SEK"):
        if not ids or len(ids) > 100:
            raise ValueError("Request must contain 1–100 coin IDs")
        try:
            async with self.session.get(
                "https://api.coingecko.com/api/v3/simple/price",
                params={"ids": ",".join(ids), "vs_currencies": currency.lower(), "include_last_updated_at": "true"},
                headers={"x-cg-demo-api-key": self.key, "Accept": "application/json"},
                timeout=aiohttp.ClientTimeout(total=15), allow_redirects=False,
            ) as response:
                if response.status == 401:
                    raise AuthenticationError("CoinGecko HTTP 401: Demo API key rejected")
                if response.status == 429:
                    raise ProviderError("CoinGecko HTTP 429: rate limit reached")
                if response.status != 200:
                    raise ProviderError(f"CoinGecko HTTP {response.status}")
                payload = json.loads(await response.text(), parse_float=Decimal)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            raise ProviderError("CoinGecko request or decoding failed") from None
        if not isinstance(payload, dict):
            raise ProviderError("Unexpected CoinGecko response")
        quotes = parse_quotes(payload, ids, currency, datetime.now(timezone.utc))
        if not quotes:
            raise ProviderError("No valid quotes returned")
        return quotes
