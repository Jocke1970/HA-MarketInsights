"""Optional Twelve Data collector."""
import asyncio
import json
from datetime import datetime, timezone
from decimal import Decimal
import aiohttp
from .twelve_parser import parse_quote
from .client import ProviderError

class TwelveClient:
    def __init__(self, session, key, budget=None):
        self.session = session
        self.key = key.strip()
        from .budget import RequestBudget
        self.budget = budget if budget is not None else RequestBudget()
        self.diagnostics = {}
        self.market_open = {}

    async def search_stocks(self, query):
        from ..stock_watchlist import stock_search_rows
        try:
            await self.budget.acquire()
            async with self.session.get("https://api.twelvedata.com/symbol_search",params={"symbol":query,"outputsize":30},headers={"Authorization":"apikey "+self.key},timeout=aiohttp.ClientTimeout(total=15),allow_redirects=False) as response:
                if response.status==429:
                    self.budget.backoff()
                if response.status!=200:
                    raise ProviderError("Stock search unavailable")
                payload=await response.json()
                if isinstance(payload,dict) and payload.get("code")==429:
                    self.budget.backoff()
                if not isinstance(payload,dict) or payload.get("status")=="error":
                    raise ProviderError("Stock search unavailable")
                return stock_search_rows(payload)
        except (aiohttp.ClientError,asyncio.TimeoutError,ValueError):
            raise ProviderError("Stock search failed") from None

    async def fetch(self, symbols, *, watch_stocks=(), primary=True):
        quotes = []
        self.diagnostics = {}
        self.market_open = {}
        for symbol in symbols:
            mic=watch_stocks[symbol]["mic_code"] if symbol in watch_stocks else None
            try:
                await self.budget.acquire(primary=primary)
                async with self.session.get("https://api.twelvedata.com/quote",
                    params={"symbol":symbol,"interval":"1min",**({"mic_code":mic} if mic else {})},
                    headers={"Authorization":"apikey "+self.key},
                    timeout=aiohttp.ClientTimeout(total=15), allow_redirects=False) as response:
                    if response.status==429:
                        self.budget.backoff()
                    if response.status in (401, 403, 429):
                        self.diagnostics[symbol] = f'HTTP {response.status}'
                        break
                    if response.status != 200:
                        self.diagnostics[symbol] = f'HTTP {response.status}'
                        continue
                    payload = json.loads(await response.text(), parse_float=Decimal)
                    if not isinstance(payload, dict):
                        self.diagnostics[symbol] = "Invalid response"
                        continue
                    if payload.get("status") == "error":
                        code = payload.get("code")
                        self.diagnostics[symbol] = f"Provider error {code}" if isinstance(code, int) else "Provider error"
                        if code==429:
                            self.budget.backoff()
                        if code in (401, 403, 429):
                            break
                        continue
                    quotes.append(parse_quote(symbol, payload, datetime.now(timezone.utc),watch_stock=mic is not None,expected_mic=mic))
                    flag = payload.get("is_market_open")
                    self.market_open[symbol] = flag if isinstance(flag, bool) else None
                    self.diagnostics[symbol] = "ok"
            except ProviderError:
                self.diagnostics[symbol] = "Local request budget busy or exhausted"
                break
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError, ArithmeticError, OSError):
                self.diagnostics[symbol] = "Transport or quote validation failed"
                continue
        for symbol in symbols:
            self.diagnostics.setdefault(symbol, "Not attempted")
        if not quotes:
            raise ProviderError("Twelve Data: no valid completed quotes; check API access")
        return quotes

    async def discovery_quote(self,symbol):
        """Independent read; do not overwrite live coordinator diagnostics."""
        await self.budget.acquire()
        async with self.session.get("https://api.twelvedata.com/quote",
            params={"symbol":symbol,"exchange":"NASDAQ","interval":"1min"},
            headers={"Authorization":"apikey "+self.key},
            timeout=aiohttp.ClientTimeout(total=15),allow_redirects=False) as response:
            if response.status==429:
                self.budget.backoff()
            if response.status!=200:
                exc=ProviderError("Stock discovery unavailable")
                exc.stop_scan=response.status in (401,403,429)
                raise exc
            payload=await response.json()
            if isinstance(payload,dict) and payload.get("status")=="error":
                if payload.get("code")==429:
                    self.budget.backoff()
                exc=ProviderError("Stock discovery provider error")
                exc.stop_scan=payload.get("code") in (401,403,429)
                raise exc
            return payload
