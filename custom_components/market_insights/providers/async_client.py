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

    async def fetch(self, ids, currency="SEK", *, include_usd=False):
        if not ids or len(ids) > 100:
            raise ValueError("Request must contain 1–100 coin IDs")
        try:
            async with self.session.get(
                "https://api.coingecko.com/api/v3/simple/price",
                params={"ids": ",".join(ids), "vs_currencies": "sek,usd" if include_usd and currency == "SEK" else currency.lower(), "include_last_updated_at": "true"},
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
        received = datetime.now(timezone.utc)
        quotes = parse_quotes(payload, ids, currency, received)
        if not quotes:
            raise ProviderError("No valid quotes returned")
        if include_usd and currency == "SEK":
            quotes.extend(parse_quotes(payload, ids, "USD", received))
        return quotes

    async def fetch_history(self, request):
        """Fetch external chart history without inserting live quotes."""
        from .history import validate_demo, parse_history
        validate_demo(request, datetime.now(timezone.utc))
        coin = request.instrument_id.removeprefix("crypto:")
        params = {"vs_currency": request.currency.lower(),
                  "from": int(request.start.timestamp()), "to": int(request.end.timestamp()),
                  "interval": request.interval}
        try:
            async with self.session.get(
                f"https://api.coingecko.com/api/v3/coins/{coin}/market_chart/range",
                params=params,
                headers={"x-cg-demo-api-key": self.key, "Accept": "application/json"},
                timeout=aiohttp.ClientTimeout(total=30), allow_redirects=False,
            ) as response:
                if response.status == 401:
                    raise AuthenticationError("CoinGecko HTTP 401: Demo API key rejected")
                if response.status == 429:
                    raise ProviderError("CoinGecko HTTP 429: rate limit reached")
                if response.status != 200:
                    raise ProviderError(f"CoinGecko history HTTP {response.status}")
                payload = json.loads(await response.text(), parse_float=Decimal)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            raise ProviderError("CoinGecko history request or decoding failed") from None
        return parse_history(request, payload, datetime.now(timezone.utc))

    async def search(self, query):
        """Bounded provider search; no credentials exposed to the UI."""
        from ..watchlist import valid_id
        try:
            async with self.session.get("https://api.coingecko.com/api/v3/search",
                params={"query":query}, headers={"x-cg-demo-api-key":self.key,"Accept":"application/json"},
                timeout=aiohttp.ClientTimeout(total=15),allow_redirects=False) as response:
                if response.status != 200:
                    raise ProviderError(f"CoinGecko search HTTP {response.status}")
                payload=await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            raise ProviderError("CoinGecko search failed") from None
        rows=payload.get("coins",[]) if isinstance(payload,dict) else []
        if not isinstance(rows,list):
            raise ProviderError("Invalid search response")
        return [{"id":r["id"],"symbol":r["symbol"],"name":r["name"]} for r in rows[:20]
                if isinstance(r,dict) and valid_id(r.get("id")) and isinstance(r.get("symbol"),str)
                and 1<=len(r["symbol"])<=32 and isinstance(r.get("name"),str) and 1<=len(r["name"])<=120]

    async def coin_metadata(self, coin):
        """Resolve exact provider ID, not a second fuzzy search."""
        from ..watchlist import valid_id, normalize
        if not valid_id(coin):
            raise ValueError("Invalid ID")
        try:
            async with self.session.get(
                f"https://api.coingecko.com/api/v3/coins/{coin}",
                params={"localization":"false","tickers":"false","market_data":"false","community_data":"false","developer_data":"false","sparkline":"false"},
                headers={"x-cg-demo-api-key":self.key,"Accept":"application/json"},
                timeout=aiohttp.ClientTimeout(total=15),allow_redirects=False,
            ) as response:
                if response.status == 404:
                    return None
                if response.status != 200:
                    raise ProviderError(f"CoinGecko metadata HTTP {response.status}")
                row=await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError):
            raise ProviderError("CoinGecko metadata request failed") from None
        if not isinstance(row,dict) or row.get("id")!=coin:
            raise ProviderError("Unexpected CoinGecko metadata")
        return normalize([{"id":coin,"symbol":row.get("symbol"),"name":row.get("name")}],[])[coin]

    async def coin_icon(self, coin):
        from ..watchlist import valid_id
        if not valid_id(coin):
            return None
        async with self.session.get(
            f"https://api.coingecko.com/api/v3/coins/{coin}",
            params={"localization":"false","tickers":"false","market_data":"false","community_data":"false","developer_data":"false","sparkline":"false"},
            headers={"x-cg-demo-api-key":self.key,"Accept":"application/json"},
            timeout=aiohttp.ClientTimeout(total=10),allow_redirects=False,
        ) as response:
            if response.status!=200:
                return None
            row=await response.json()
        if not isinstance(row,dict) or row.get("id")!=coin or not isinstance(row.get("image"),dict):
            return None
        return row["image"].get("small")

    async def _discovery_get(self,path,params=None):
        async with self.session.get("https://api.coingecko.com/api/v3/"+path,params=params,
            headers={"x-cg-demo-api-key":self.key,"Accept":"application/json"},
            timeout=aiohttp.ClientTimeout(total=15),allow_redirects=False) as response:
            if response.status!=200:
                raise ProviderError(f"CoinGecko discovery HTTP {response.status}")
            return await response.json()

    async def discovery_markets(self):
        return await self._discovery_get("coins/markets",{"vs_currency":"usd","order":"market_cap_desc","per_page":100,"page":1,"sparkline":"false","price_change_percentage":"1h,24h,7d"})

    async def discovery_trending(self):
        return await self._discovery_get("search/trending")
