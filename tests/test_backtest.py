import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from tempfile import TemporaryDirectory
from custom_components.market_insights.models import Quote
from custom_components.market_insights.backtest import replay,save_result

class BacktestTests(unittest.TestCase):
    start=datetime(2026,12,6,12,tzinfo=timezone.utc)
    end=start+timedelta(hours=2)
    universe=(("crypto:bitcoin","coingecko"),)
    def data(self):
        return [Quote("crypto:bitcoin","SEK",Decimal(200+i),
                      self.start+timedelta(minutes=15*i-1),
                      self.start+timedelta(minutes=15*i),"coingecko") for i in range(-95,9)]
    def run_replay(self,q):
        return replay(q,self.start,self.end,self.universe)
    def test_reproducibility(self):
        q=self.data()
        self.assertEqual(self.run_replay(q),self.run_replay(reversed(q)))
    def test_benchmarks_and_timing(self):
        r={x.strategy:x for x in self.run_replay(self.data()).results}
        self.assertEqual(len(r),8)
        self.assertEqual(r["cash_only"].final.equity,Decimal("10000"))
        self.assertEqual(len(r["buy_hold"].trades),1)
        for x in r.values():
            for trade in x.trades:
                self.assertGreater(trade.observed_at,trade.decision_at)
                self.assertLess(datetime.fromisoformat(trade.execution.executed_at),self.end)
                self.assertGreaterEqual(trade.execution.executed_at,trade.received_at)
    def test_future_ignored(self):
        q=self.data()
        future=Quote("crypto:bitcoin","SEK",Decimal("999"),self.end,self.end+timedelta(seconds=1),"coingecko")
        self.assertEqual(self.run_replay(q),self.run_replay(q+[future]))
    def test_no_history(self):
        r=self.run_replay([])
        self.assertTrue(all(not x.trades for x in r.results))
    def test_missing_marks(self):
        q=[q for q in self.data() if q.received_at<=self.start+timedelta(minutes=15)]
        r=next(x for x in self.run_replay(q).results if x.strategy=="buy_hold")
        self.assertEqual(len(r.trades),1)
        self.assertIsNone(r.final.equity)
        self.assertIsNone(r.max_drawdown_pct)
        self.assertLess(r.valuation_coverage,1)
    def test_report(self):
        with TemporaryDirectory() as d:
            result=self.run_replay(self.data())
            p=save_result(result,d,"test")
            self.assertTrue(p.exists())
            with self.assertRaises(FileExistsError):
                save_result(result,d,"test")
    def test_duplicate(self):
        q=self.data()
        self.assertEqual(self.run_replay(q),self.run_replay(q+[q[0]]))
    def test_conflict(self):
        q=self.data()
        from dataclasses import replace
        with self.assertRaises(ValueError):
            self.run_replay(q+[replace(q[0],price=Decimal("999"))])
