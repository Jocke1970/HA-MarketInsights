import sqlite3
import unittest
from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from tempfile import TemporaryDirectory
from unittest.mock import patch
from custom_components.market_insights.backtest import replay
from custom_components.market_insights.championship import Season,standings
from custom_components.market_insights.championship_state import IncrementalChampionshipStore
from custom_components.market_insights.championship_incremental import ReplayState
from custom_components.market_insights.models import Quote
from custom_components.market_insights.portfolio import Policy

START=datetime(2026,12,5,23,tzinfo=timezone.utc)
STEP=timedelta(minutes=15)
UNIVERSE=(("crypto:bitcoin","coingecko"),("crypto:ethereum","coingecko"))
SEASON=Season("preseason_test",START,START+STEP*20,UNIVERSE)

def quotes():
    rows=[]
    for i in range(-105,21):
        if i in (9,10,11,12):
            continue
        at=START+STEP*i
        for j,(instrument,source) in enumerate(UNIVERSE):
            # exact tick receipts plus intratick receipts; gaps and reversing trends
            price=Decimal(400+i if i<5 else 405-(i-5)*4)+j*100
            rows.append(Quote(instrument,"SEK",price,at-timedelta(seconds=1),at,source))
            if i>=0:
                rows.append(Quote(instrument,"SEK",price+1,at+timedelta(minutes=3),at+timedelta(minutes=4),source))
    return rows

class IncrementalTests(unittest.TestCase):
    def test_equivalence_at_every_cutoff_and_restart(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            for n in (1,2,4,8,12,15,20):
                end=START+STEP*n
                store=IncrementalChampionshipStore(d)
                actual=store.advance(SEASON,rows,end)
                expected=replay(rows,START,end,UNIVERSE)
                self.assertEqual(actual,expected)
                for kind in ("day","week","month","season"):
                    self.assertEqual(standings(SEASON,actual,kind,end),standings(SEASON,expected,kind,end))
                self.assertEqual(store.advance(SEASON,list(reversed(rows)),end),actual)
                self.assertIsNone(store.evidence(SEASON.id,end))
            self.assertTrue(any(r.trades for r in actual.results))
            self.assertTrue(any(s.equity is None for r in actual.results for s in r.snapshots))
            evidence=store.evidence(SEASON.id,START)
            self.assertEqual(len(evidence["decisions"]),2)
            self.assertEqual(len(evidence["decisions"][0]["signals"]),8)
            self.assertTrue(evidence["receipts"])
            self.assertEqual(len(evidence["snapshots"]),8)

    def test_exact_boundary_receipt_preview_not_committed(self):
        rows=[q for q in quotes() if q.received_at<=START or q.received_at in (START+STEP,START+STEP*2)]
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            first=store.advance(SEASON,rows,START+STEP)
            second=store.advance(SEASON,rows,START+STEP*2)
            self.assertFalse(any(r.trades for r in first.results))
            self.assertTrue(any(r.trades for r in second.results))
            self.assertEqual(second,replay(rows,START,START+STEP*2,UNIVERSE))
            self.assertEqual(store.evidence(SEASON.id,START+STEP)["at"],(START+STEP).isoformat(timespec="microseconds"))

    def test_rules_and_official_lock(self):
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            store.advance(SEASON,[],START+STEP)
            with self.assertRaisesRegex(ValueError,"locked"):
                store.advance(replace(SEASON,policy=Policy(initial_cash=Decimal("20000"))),[],START+STEP*2)
            with self.assertRaisesRegex(ValueError,"Official"):
                store.advance(replace(SEASON,id="official",official=True),[],START+STEP)
            with self.assertRaises(ValueError):
                store.advance(SEASON,[],START)

    def test_late_backdated_receipt_rejected(self):
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            rows=quotes()
            first=store.advance(SEASON,rows,START+STEP)
            late=Quote(UNIVERSE[0][0],"SEK",Decimal(100),START-timedelta(seconds=5),START,UNIVERSE[0][1])
            with self.assertRaisesRegex(ValueError,"prefix changed"):
                store.advance(SEASON,rows+[late],START+STEP*2)
            self.assertEqual(store.advance(SEASON,rows,START+STEP),first)

    def test_failed_advance_rolls_back_all_intervals_and_state(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            first=store.advance(SEASON,rows,START+STEP)
            original=ReplayState.step
            def fail(state,receipts,**kwargs):
                if state.next_tick==START+STEP*2:
                    raise RuntimeError("injected crash")
                return original(state,receipts,**kwargs)
            with patch.object(ReplayState,"step",fail):
                with self.assertRaisesRegex(RuntimeError,"injected"):
                    store.advance(SEASON,rows,START+STEP*3)
            store=IncrementalChampionshipStore(d)
            self.assertIsNone(store.evidence(SEASON.id,START+STEP))
            self.assertEqual(store.advance(SEASON,rows,START+STEP),first)
            self.assertEqual(store.advance(SEASON,rows,START+STEP*3),replay(rows,START,START+STEP*3,UNIVERSE))

    def test_checkpoint_and_interval_corruption_fail_closed(self):
        for table,column in (("runs","state_digest"),("intervals","digest")):
            with self.subTest(table=table), TemporaryDirectory() as d:
                store=IncrementalChampionshipStore(d)
                store.advance(SEASON,[],START+STEP)
                with sqlite3.connect(store.path) as db:
                    db.execute("UPDATE "+table+" SET "+column+"='bad'")
                with self.assertRaisesRegex(ValueError,"Corrupt"):
                    store.advance(SEASON,[],START+STEP*2)
