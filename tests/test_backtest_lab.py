import sys
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from tempfile import TemporaryDirectory
from decimal import Decimal
from custom_components.market_insights.backtest_lab import validate, run, list_reports, load_report
from custom_components.market_insights.storage import QuoteStore
from custom_components.market_insights.models import Quote

class LabTest(unittest.TestCase):
    def setUp(self):
        self.start=datetime(2026,12,6,tzinfo=timezone.utc)
        self.end=self.start+timedelta(hours=1)
        self.body={"start":self.start.isoformat(),"end":self.end.isoformat(),"coins":["bitcoin"],"policy":{"initial_cash":"10000"}}
    def test_validate(self):
        self.assertEqual(validate(self.body,["bitcoin"],self.end)[2],(("crypto:bitcoin","coingecko"),))
        for change in ({"coins":[]},{"coins":["unknown"]},{"end":(self.start+timedelta(days=8)).isoformat()},{"policy":{"fee_bps":"NaN"}},{"start":"2026-12-06T00:00:00"}):
            with self.assertRaises(ValueError):
                validate({**self.body,**change},["bitcoin"],self.end+timedelta(days=9))
    def test_isolated_report(self):
        with TemporaryDirectory() as directory:
            store=QuoteStore(directory)
            args=validate(self.body,["bitcoin"],self.end)
            with self.assertRaises(ValueError):
                run(store,*args)
            store.append([Quote("crypto:bitcoin","SEK",Decimal("450000"),self.start,self.start,"coingecko")])
            result=run(store,*args)
            self.assertEqual(len(result["report"]["results"]),8)
            self.assertEqual(len(list_reports(directory)["reports"]),1)
            saved=load_report(directory,result["id"])
            self.assertEqual(saved["report"]["input_digest"],result["report"]["input_digest"])
            self.assertEqual(len(store.history_as_of("crypto:bitcoin","SEK","coingecko",self.start,self.end)),1)
            with self.assertRaises(ValueError):
                load_report(directory,"../market")
