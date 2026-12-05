"""Bounded in-memory historical cache; never writes live observations."""
import asyncio
from collections import OrderedDict
from datetime import timedelta
from time import monotonic

class HistoryCache:
    def __init__(self, provider, ttl=86400, capacity=32, cooldown=2):
        self.provider = provider
        self.ttl = ttl
        self.capacity = capacity
        self.cooldown = cooldown
        self.entries = OrderedDict()
        self.lock = asyncio.Lock()
        self.next_request = 0

    async def get(self, request):
        async with self.lock:
            now = monotonic()
            for key, (expires, _) in list(self.entries.items()):
                if expires <= now:
                    del self.entries[key]
            if request in self.entries:
                self.entries.move_to_end(request)
                return self.entries[request][1]
            from .providers.client import ProviderError
            if now < self.next_request:
                raise ProviderError("Historical request cooldown; retry shortly")
            self.next_request = now + self.cooldown
            result = await self.provider.fetch_history(request)
            self.entries[request] = (monotonic() + self.ttl, result)
            while len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
            return result
