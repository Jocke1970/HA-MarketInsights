import sqlite3
import unittest
from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from tempfile import TemporaryDirectory
from custom_components.market_insights.backtest import replay,STEP
from custom_components.market_insights.championship_state import IncrementalChampionshipStore
from custom_components.market_insights.championship_trades import read_trades
from custom_components.market_insights.championship import Season
from custom_components.market_insights.models import Quote
from custom_components.market_insights.portfolio import Policy

START=datetime(2026,12,5,23,tzinfo=timezone.utc)
UNIVERSE=(("crypto:bitcoin","coingecko"),)
SEASON=Season("trade_projection_test",START,START+STEP*110,UNIVERSE)
def inputs():
    rows=[]
    for i in range(-100,107):
        at=START+STEP*i
        rows.append(Quote("crypto:bitcoin","SEK",Decimal(1000+i),
                          at-timedelta(seconds=1),at,"coingecko"))
    return rows

class TradesTests(unittest.TestCase):
    def test_paging_matches_committed_fills_and_no_writes(self):
        rows=inputs()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            cutoff=START+STEP*106
            store.advance(SEASON,rows,cutoff,compact=True,summary=True)
            with sqlite3.connect(store.path) as db:
                before=db.execute("select count(*) from intervals").fetchone()
            expected=replay(rows,START,cutoff,UNIVERSE)
            for strategy in ("buy_hold","random","cash_only"):
                cursor=None
                got=[]
                while True:
                    page=read_trades(store.path,SEASON,"season",cutoff,strategy,cursor)
                    got.extend(page["trades"])
                    cursor=datetime.fromisoformat(page["next_before"]) if page["next_before"] else None
                    if cursor is None:break
                exp=next(r for r in expected.results if r.strategy==strategy)
                expected_fills=[t for t in exp.trades if t.execution.status=="filled"]
                self.assertEqual(len(got),len(expected_fills))
                self.assertEqual({t["execution"]["executed_at"] for t in got},
                                 {t.execution.executed_at for t in expected_fills})
            with sqlite3.connect(store.path) as db:
                self.assertEqual(before,db.execute("select count(*) from intervals").fetchone())
    def test_reject_invalid_or_missing_projection(self):
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            cutoff=START+STEP*3
            store.advance(SEASON,[],cutoff,compact=True,summary=True)
            for strategy,before in [("bad",None),("buy_hold",START+timedelta(minutes=1)),("buy_hold",cutoff+STEP)]:
                with self.assertRaises(ValueError):
                    read_trades(store.path,SEASON,"season",cutoff,strategy,before)
            with sqlite3.connect(store.path) as db:
                db.execute("delete from result_projection where at=(select min(at) from result_projection)")
            with self.assertRaises(ValueError):
                read_trades(store.path,SEASON,"season",cutoff,"buy_hold")
