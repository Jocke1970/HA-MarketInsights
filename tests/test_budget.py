import unittest
from custom_components.market_insights.providers.budget import RequestBudget
from custom_components.market_insights.providers.client import ProviderError

class BudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_shared_limits_and_expiry(self):
        t=[0.]
        async def sleep(s):
            t[0]+=s
        b=RequestBudget(lambda:t[0],sleep)
        for _ in range(6):
            await b.acquire()
        with self.assertRaises(ProviderError):
            await b.acquire()
        await b.acquire(primary=True)
        await b.acquire(primary=True)
        await b.acquire(primary=True)
        self.assertGreaterEqual(t[0],60)
        self.assertEqual(len(b.minute),1)
    async def test_backoff(self):
        b=RequestBudget(lambda:0)
        b.backoff()
        with self.assertRaises(ProviderError):
            await b.acquire()
    async def test_daily_cap(self):
        b=RequestBudget(lambda:100)
        b.day.extend([0]*700)
        with self.assertRaises(ProviderError):
            await b.acquire(primary=True)
