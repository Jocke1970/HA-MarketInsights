import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from tempfile import TemporaryDirectory
from custom_components.market_insights.models import Quote
from custom_components.market_insights.analysis.signals import evaluate,Action
from custom_components.market_insights.signal_store import SignalStore

class SignalTests(unittest.TestCase):
    now=datetime(2026,12,6,12,tzinfo=timezone.utc)
    def quotes(self,values):
        return [Quote("crypto:bitcoin","SEK",Decimal(str(v)),
            self.now-timedelta(minutes=(len(values)-i-1)*15+1),
            self.now-timedelta(minutes=(len(values)-i-1)*15),"coingecko") for i,v in enumerate(values)]
    def evaluate(self,q,now=None):
        return evaluate(q,"crypto:bitcoin","SEK","coingecko",now or self.now)
    def test_strategies(self):
        s=self.evaluate(self.quotes([100]*96))
        self.assertEqual(len(s),8)
        self.assertTrue(all(x.simulation_only for x in s))
        self.assertEqual({x.strategy:x.action for x in s}["cash_only"],Action.HOLD)
        self.assertEqual({x.strategy:x.action for x in s}["combined"],Action.HOLD)
    def test_direction(self):
        s={x.strategy:x for x in self.evaluate(self.quotes([100+i for i in range(96)]))}
        self.assertEqual(s["trend"].action,Action.BUY)
        self.assertEqual(s["rsi"].action,Action.SELL)
    def test_warmup_and_stale(self):
        for quotes in (self.quotes([100]*10),[]):
            s=self.evaluate(quotes)
            self.assertTrue(all(x.action==Action.BLOCKED for x in s if x.strategy!="cash_only"))
        s=self.evaluate(self.quotes([100]*96),self.now+timedelta(minutes=45))
        self.assertTrue(all(x.action==Action.BLOCKED for x in s if x.strategy!="cash_only"))
    def test_future_not_used(self):
        q=self.quotes([100]*96)
        future=Quote("crypto:bitcoin","SEK",Decimal("999"),self.now,self.now+timedelta(seconds=1),"coingecko")
        self.assertEqual(self.evaluate(q),self.evaluate(q+[future]))
    def test_random_reproducible(self):
        q=self.quotes([100]*96)
        self.assertEqual(self.evaluate(q),self.evaluate(q))
    def test_identity(self):
        with self.assertRaises(ValueError):
            evaluate(self.quotes([100]),"crypto:ethereum","SEK","coingecko",self.now)
    def test_ledger(self):
        s=self.evaluate(self.quotes([100]*96))
        with TemporaryDirectory() as d:
            store=SignalStore(d)
            self.assertEqual(store.append("development",s),8)
            changed=self.evaluate(self.quotes([100+i for i in range(96)]))
            self.assertEqual(store.append("development",changed),0)
            store=SignalStore(d)
            self.assertEqual(len(store.history("development")),8)
            self.assertTrue(all(x["input_digest"]==s[0].input_digest for x in store.history("development")))
            self.assertEqual(store.append("backtest-001",changed),8)
            self.assertEqual(len(store.history("backtest-001")),8)
