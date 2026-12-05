import unittest
from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal as D
from tempfile import TemporaryDirectory
from custom_components.market_insights.models import Quote
from custom_components.market_insights.analysis.signals import evaluate,Action
from custom_components.market_insights.portfolio import Policy,initial,execute,value
from custom_components.market_insights.portfolio_store import PortfolioStore

class PortfolioTests(unittest.TestCase):
    now=datetime(2026,12,6,12,tzinfo=timezone.utc)
    policy=Policy()
    def signal(self,action=Action.BUY,strategy="trend",at=None):
        at=at or self.now
        s=next(s for s in evaluate([],"crypto:bitcoin","SEK","coingecko",at) if s.strategy==strategy)
        return replace(s,action=action)
    def quote(self,price="100",at=None):
        at=at or self.now+timedelta(minutes=1)
        return Quote("crypto:bitcoin","SEK",D(price),at,at,"coingecko")
    def buy(self):
        return execute(initial(self.policy),self.policy,self.signal(),self.quote(),self.now+timedelta(minutes=1))
    def test_round_trip(self):
        state,buy=self.buy()
        self.assertEqual(buy.status,"filled")
        self.assertLessEqual(-buy.cash_delta,D("2000"))
        self.assertGreater(state.cash,D("8000")-D(".01"))
        self.assertGreater(buy.execution_price,buy.reference_price)
        at=self.now+timedelta(minutes=15)
        later=at+timedelta(minutes=1)
        state2,sell=execute(state,self.policy,self.signal(Action.SELL,at=at),self.quote("110",later),later)
        self.assertFalse(state2.positions)
        self.assertEqual(state2.cash-self.policy.initial_cash,state2.realized_pnl)
        self.assertGreater(state2.realized_pnl,0)
        self.assertEqual(state2.fees_paid,buy.fee+sell.fee)
    def test_no_repeat_or_short(self):
        state,_=self.buy()
        _,e=execute(state,self.policy,self.signal(),self.quote(),self.now+timedelta(minutes=1))
        self.assertEqual(e.reason,"already_holding")
        _,e=execute(initial(self.policy),self.policy,self.signal(Action.SELL),self.quote(),self.now+timedelta(minutes=1))
        self.assertEqual(e.reason,"no_sellable_position")
    def test_no_lookahead(self):
        for at in (self.now,self.now+timedelta(minutes=2)):
            _,e=execute(initial(self.policy),self.policy,self.signal(),self.quote(at=at),self.now+timedelta(minutes=1))
            self.assertEqual(e.reason,"quote_not_eligible")
    def test_expiry(self):
        _,e=execute(initial(self.policy),self.policy,self.signal(),self.quote(),self.now+timedelta(minutes=31))
        self.assertEqual(e.reason,"expired_signal")
    def test_mark_to_market(self):
        state,_=self.buy()
        mark=value(state,self.policy,[self.quote("110")],self.now+timedelta(minutes=1))
        self.assertEqual(mark.equity-self.policy.initial_cash,mark.unrealized_pnl+mark.realized_pnl)
        self.assertIsNone(value(state,self.policy,[],self.now).equity)
    def test_benchmarks(self):
        _,e=execute(initial(self.policy),self.policy,self.signal(strategy="cash_only"),self.quote(),self.now+timedelta(minutes=1))
        self.assertEqual(e.reason,"non_trade_signal")
        state,_=self.buy()
        _,e=execute(state,self.policy,self.signal(Action.SELL,"buy_hold"),self.quote(),self.now+timedelta(minutes=1))
        self.assertEqual(e.reason,"no_sellable_position")
    def test_persistence_and_duplicate(self):
        with TemporaryDirectory() as d:
            store=PortfolioStore(d)
            s=self.signal()
            state,_,new=store.apply("test",self.policy,s,self.quote(),self.now+timedelta(minutes=1))
            self.assertTrue(new)
            store=PortfolioStore(d)
            self.assertEqual(store.load("test","trend","1.0.0"),state)
            again,_,new=store.apply("test",self.policy,s,self.quote(),self.now+timedelta(minutes=1))
            self.assertFalse(new)
            self.assertEqual(again,state)
            self.assertEqual(len(store.history("test","trend","1.0.0")),1)
            with self.assertRaises(ValueError):
                store.apply("test",Policy(initial_cash=D("20000")),s,self.quote(),self.now+timedelta(minutes=1))
            other,_,_=store.apply("other",self.policy,s,self.quote(),self.now+timedelta(minutes=1))
            self.assertEqual(other,state)
    def test_retry(self):
        with TemporaryDirectory() as d:
            store=PortfolioStore(d)
            _,_,new=store.apply("test",self.policy,self.signal(),None,self.now)
            self.assertFalse(new)
            _,e,new=store.apply("test",self.policy,self.signal(),self.quote(),self.now+timedelta(minutes=1))
            self.assertTrue(new)
            self.assertEqual(e["status"],"filled")
