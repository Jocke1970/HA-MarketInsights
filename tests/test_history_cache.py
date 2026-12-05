import unittest
from custom_components.market_insights.history_cache import HistoryCache

class FakeProvider:
    def __init__(self): self.calls=0
    async def fetch_history(self, request):
        self.calls+=1
        return request

class CacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_reuse_and_bound(self):
        p=FakeProvider()
        cache=HistoryCache(p, capacity=1, cooldown=0)
        self.assertEqual(await cache.get("a"),"a")
        await cache.get("a")
        self.assertEqual(p.calls,1)
        await cache.get("b")
        await cache.get("a")
        self.assertEqual(p.calls,3)
    async def test_expiry(self):
        p=FakeProvider()
        cache=HistoryCache(p,ttl=0,cooldown=0)
        await cache.get("a")
        await cache.get("a")
        self.assertEqual(p.calls,2)
