import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from custom_components.market_insights.models import Quote
from custom_components.market_insights.providers.client import ProviderError
from custom_components.market_insights.collection_recovery import (
    ExtraRequestBudget, collect_bucket, live_snapshot, quarter_start, POLL_MINUTES,
)

class BucketTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now=datetime(2026,12,12,14,5,tzinfo=timezone.utc)
        self.calls=0
        self.evidence={}
        self.budget=ExtraRequestBudget(clock=lambda:self.now.timestamp())
    def quote(self,minute,coin="bitcoin",currency="SEK"):
        return Quote("crypto:"+coin,currency,Decimal("100"),
                     self.now.replace(minute=0,second=0,microsecond=0)+timedelta(minutes=minute),
                     self.now,"coingecko")
    async def sleep(self,delay):
        self.now+=timedelta(seconds=delay)
    async def run_collection(self,*responses,coins=("bitcoin",)):
        owner=self
        class Client:
            async def fetch(self,ids,include_usd=False):
                self.assert_ids=ids
                response=responses[owner.calls]
                owner.calls+=1
                if isinstance(response,Exception):
                    raise response
                return response()
        return await collect_bucket(Client(),coins,self.budget,clock=lambda:self.now,
                                    sleep=self.sleep,evidence=self.evidence)
    async def test_boundary_reproduction_and_recovery(self):
        first=lambda:[self.quote(-2),self.quote(-2,currency="USD")]
        second=lambda:[self.quote(6),self.quote(6,currency="USD")]
        rows=await self.run_collection(first,second)
        self.assertEqual(len(rows),4)
        self.assertEqual(self.calls,2)
        self.assertEqual(self.evidence["initial_missing_bucket_coins"],["bitcoin"])
        self.assertEqual(self.evidence["remaining_missing_bucket_coins"],[])
        self.assertEqual(self.evidence["retry_status"],"ok")
        self.assertEqual(rows[0].observed_at.minute,58)
        self.assertEqual(rows[0].received_at.minute,5)
        live,usd=live_snapshot(rows)
        self.assertEqual(live["crypto:bitcoin"].observed_at.minute,6)
        self.assertEqual(usd["crypto:bitcoin"].received_at,live["crypto:bitcoin"].received_at)
    async def test_fresh_no_extra(self):
        await self.run_collection(lambda:[self.quote(4)])
        self.assertEqual(self.calls,1)
        self.assertEqual(self.evidence["retry_status"],"not_needed")
    async def test_partial_and_failed_retry_preserve_first(self):
        rows=await self.run_collection(lambda:[self.quote(4)],ProviderError("CoinGecko HTTP 429: rate limit reached"),coins=("bitcoin","ethereum"))
        self.assertEqual(len(rows),1)
        self.assertEqual(self.evidence["remaining_missing_bucket_coins"],["ethereum"])
        self.assertEqual(self.evidence["retry_failure"],"rate_limit")
        self.assertEqual(self.calls,2)
    async def test_initial_rate_limit_and_auth_no_retry(self):
        for message in ("CoinGecko HTTP 429: rate limit reached","CoinGecko HTTP 401: Demo API key rejected"):
            self.calls=0
            with self.assertRaises(ProviderError):
                await self.run_collection(ProviderError(message))
            self.assertEqual(self.calls,1)
    async def test_transport_uses_single_extra(self):
        rows=await self.run_collection(ProviderError("CoinGecko request or decoding failed"),lambda:[self.quote(-1)])
        self.assertEqual(len(rows),1)
        self.assertEqual(self.calls,2)
        self.assertEqual(self.evidence["retry_reason"],"transport_or_decode")
        self.assertEqual(self.evidence["remaining_missing_bucket_coins"],["bitcoin"])
    async def test_deadline(self):
        self.now=self.now.replace(minute=14,second=30)
        await self.run_collection(lambda:[self.quote(-1)])
        self.assertEqual(self.calls,1)
        self.assertEqual(self.evidence["retry_status"],"skipped_deadline")
    async def test_budget(self):
        for _ in range(8):
            self.assertTrue(self.budget.reserve())
        await self.run_collection(lambda:[self.quote(-1)])
        self.assertEqual(self.calls,1)
        self.assertEqual(self.evidence["retry_status"],"skipped_budget")
        self.now+=timedelta(days=1)
        self.assertTrue(self.budget.reserve())
    def test_schedule_and_utc_bucket(self):
        self.assertEqual(POLL_MINUTES,(5,20,35,50))
        self.assertEqual(quarter_start(self.now),int(self.now.replace(minute=0).timestamp()))
    def test_duplicate_snapshot_and_usd_mismatch(self):
        first=self.quote(4)
        self.now+=timedelta(seconds=60)
        duplicate=self.quote(4,currency="USD")
        live,usd=live_snapshot([first,duplicate])
        self.assertEqual(live["crypto:bitcoin"],first)
        self.assertEqual(usd,{})
