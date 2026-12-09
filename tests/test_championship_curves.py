import sqlite3
import unittest
from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from tempfile import TemporaryDirectory
from custom_components.market_insights.championship_curves import read_curve
from custom_components.market_insights.championship_state import IncrementalChampionshipStore
from custom_components.market_insights.championship import Season
from custom_components.market_insights.backtest import replay,STEP
from custom_components.market_insights.models import Quote
from custom_components.market_insights.portfolio import Policy

START=datetime(2026,12,5,23,tzinfo=timezone.utc)
UNIVERSE=(("crypto:bitcoin","coingecko"),)
SEASON=Season("test_curve",START,START+STEP*20,UNIVERSE)

def inputs():
    rows=[]
    for i in range(-105,21):
        if i in (9,10,11,12,13):
            continue
        t=START+STEP*i
        rows.append(Quote(UNIVERSE[0][0],"SEK",Decimal(400+i if i<5 else 405-(i-5)*4),t-timedelta(seconds=1),t,UNIVERSE[0][1]))
    return rows

class CurveTests(unittest.TestCase):
    def test_exact_replay_marks_missing_and_sealed(self):
        rows=inputs()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            for n in (1,8,15,20):
                end=START+STEP*n
                store.advance(SEASON,rows,end,compact=True,summary=True)
                curve=read_curve(store.path,SEASON,"season",end)
                expected=replay(rows,START,end,UNIVERSE)
                self.assertEqual(curve["point_count"],n+(n==20))
                self.assertEqual(curve["sealed"],n==20)
                for i,key in enumerate(curve["strategy_ids"]):
                    result=next(r for r in expected.results if r.strategy==key)
                    marks=[p.equity for p in result.snapshots[:curve["point_count"]]]
                    self.assertEqual([None if p["equity"][i] is None else Decimal(p["equity"][i]) for p in curve["points"]],marks)
                    self.assertEqual(curve["valid_points"][key],sum(m is not None for m in marks))
                store=IncrementalChampionshipStore(d)
            self.assertTrue(any(v is None for p in curve["points"] for v in p["equity"]))
            self.assertEqual(read_curve(store.path,SEASON,"season",START+STEP*8)["point_count"],8)
    def test_missing_projection_and_wrong_run_fail_closed(self):
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            end=START+STEP*3
            store.advance(SEASON,[],end)
            with self.assertRaises(ValueError):
                read_curve(store.path,replace(SEASON,policy=Policy(initial_cash=Decimal("20000"))),"season",end)
            with sqlite3.connect(store.path) as db:
                db.execute("DELETE FROM result_projection WHERE at=(SELECT MIN(at) FROM result_projection)")
            with self.assertRaisesRegex(ValueError,"projection"):
                read_curve(store.path,SEASON,"season",end)
    def test_new_calendar_period_has_no_committed_points(self):
        season=replace(SEASON,end=START+timedelta(days=2))
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            end=START+timedelta(days=1)
            store.advance(season,[],end,compact=True,summary=True)
            result=read_curve(store.path,season,"day",end)
            self.assertEqual(result["points"],[])
            self.assertIsNone(result["last_committed_at"])
            store.advance(season,[],end+STEP,compact=True,summary=True)
            self.assertEqual(read_curve(store.path,season,"day",end+STEP)["point_count"],1)
