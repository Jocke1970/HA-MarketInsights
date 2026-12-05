import unittest
from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from tempfile import TemporaryDirectory
from custom_components.market_insights.championship import Season,seasons,status,period,standings,podium,leader_change,ZONE
from custom_components.market_insights.championship_store import ChampionshipStore
from custom_components.market_insights.backtest import replay
from custom_components.market_insights.portfolio import Policy

class ChampionshipTests(unittest.TestCase):
    universe=(("crypto:bitcoin","coingecko"),)
    start=datetime(2026,12,6,tzinfo=ZONE)
    end=start+timedelta(days=1)
    def setUp(self):
        self.season=Season("test",self.start,self.end,self.universe)
        self.report=replay([],self.start,self.end,self.universe)
    def test_calendar(self):
        pre,official=seasons(self.universe)
        self.assertEqual(pre.end,official.start)
        self.assertEqual(official.start.astimezone(timezone.utc),datetime(2026,12,31,23,tzinfo=timezone.utc))
        self.assertEqual(status(official,pre.start),"scheduled")
        self.assertEqual(status(official,official.start),"active")
        self.assertEqual(status(official,official.end),"ended")
    def test_dst(self):
        _,s=seasons(self.universe)
        p=period(s,"day",datetime(2027,3,28,12,tzinfo=ZONE))
        self.assertEqual(p.end.astimezone(timezone.utc)-p.start.astimezone(timezone.utc),timedelta(hours=23))
        p=period(s,"day",datetime(2027,10,31,12,tzinfo=ZONE))
        self.assertEqual(p.end.astimezone(timezone.utc)-p.start.astimezone(timezone.utc),timedelta(hours=25))
    def test_ties(self):
        t=standings(self.season,self.report,"day",self.end)
        self.assertTrue(t.complete and t.comparable)
        self.assertTrue(all(r.rank==1 for r in t.standings))
        self.assertEqual(len(podium(t)),8)
    def test_missing(self):
        r=self.report.results[0]
        broken=replace(r,snapshots=r.snapshots[:-1])
        report=replace(self.report,results=(broken,)+self.report.results[1:])
        t=standings(self.season,report,"day",self.end)
        self.assertFalse(t.comparable)
        self.assertTrue(all(r.rank is None for r in t.standings))
        self.assertFalse(podium(t))
    def test_partial(self):
        t=standings(self.season,self.report,"day",self.start+timedelta(hours=1))
        self.assertFalse(t.complete)
        self.assertFalse(podium(t))
    def test_rank_and_leader(self):
        r=self.report.results[0]
        changed=replace(r,snapshots=r.snapshots[:-1]+(replace(r.snapshots[-1],equity=Decimal("10100")),))
        report=replace(self.report,results=(changed,)+self.report.results[1:])
        t=standings(self.season,report,"season",self.end)
        self.assertEqual(t.standings[0].strategy,r.strategy)
        self.assertEqual(t.standings[1].rank,2)
        old=standings(self.season,report,"season",self.end-timedelta(minutes=15))
        self.assertEqual(leader_change(old,t)[1],(r.strategy,))
    def test_lock(self):
        with TemporaryDirectory() as d:
            store=ChampionshipStore(d)
            self.assertTrue(store.register(self.season))
            self.assertFalse(store.register(self.season))
            with self.assertRaises(ValueError):
                store.register(replace(self.season,policy=Policy(initial_cash=Decimal("20000"))))
            t=standings(self.season,self.report,"day",self.end)
            self.assertTrue(store.archive(self.season,t))
            store=ChampionshipStore(d)
            self.assertFalse(store.archive(self.season,t))
            self.assertEqual(len(store.history("test")),1)
            with self.assertRaises(ValueError):
                store.archive(self.season,replace(t,complete=False))
