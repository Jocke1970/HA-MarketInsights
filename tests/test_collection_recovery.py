import unittest
from custom_components.market_insights.collection_recovery import collect_live
from custom_components.market_insights.providers.client import ProviderError
class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_transient_retry(self):
        calls=[]
        class Client:
            async def fetch(self,coins,include_usd=False):
                calls.append(coins)
                if len(calls)==1:
                    raise ProviderError("CoinGecko request or decoding failed")
                return ["real provider result"]
        async def sleep(s):
            self.assertEqual(s,5)
        retries=[]
        self.assertEqual(await collect_live(Client(),["bitcoin"],sleep=sleep,on_retry=lambda:retries.append(True)),["real provider result"])
        self.assertEqual(retries,[True])
        self.assertEqual(len(calls),2)
    async def test_rate_limit_no_retry(self):
        calls=[]
        class Client:
            async def fetch(self,coins,include_usd=False):
                calls.append(coins)
                raise ProviderError("CoinGecko HTTP 429: rate limit reached")
        with self.assertRaises(ProviderError):
            await collect_live(Client(),["bitcoin"])
        self.assertEqual(len(calls),1)
