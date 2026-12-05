"""Optional Twelve Data collector."""
import asyncio
import json
from datetime import datetime, timezone
from decimal import Decimal
import aiohttp
from .twelve_parser import parse_quote
from .client import ProviderError

class TwelveClient:
    def __init__(self, session, key):
        self.session = session
        self.key = key.strip()

    async def fetch(self, symbols):
        quotes = []
        for symbol in symbols:
            try:
                async with self.session.get("https://api.twelvedata.com/quote",
                    params={"symbol":symbol,"interval":"1min"},
                    headers={"Authorization":"apikey "+self.key},
                    timeout=aiohttp.ClientTimeout(total=15), allow_redirects=False) as response:
                    if response.status in (401, 403, 429):
                        break
                    if response.status != 200:
                        continue
                    payload = json.loads(await response.text(), parse_float=Decimal)
                    if isinstance(payload, dict):
                        quotes.append(parse_quote(symbol, payload, datetime.now(timezone.utc)))
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError, ArithmeticError, OSError):
                continue
        if not quotes:
            raise ProviderError("Twelve Data: no valid completed quotes; check API access")
        return quotes
