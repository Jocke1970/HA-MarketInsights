import unittest
from tempfile import TemporaryDirectory
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from custom_components.market_insights.storage import QuoteStore
from custom_components.market_insights.models import Quote
from custom_components.market_insights.preseason import calculate

class PreseasonAnalysisTests(unittest.TestCase):
    def test_analysis_before_start(self):
        now=datetime(2026,12,5,12,tzinfo=timezone.utc)
        with TemporaryDirectory() as d:
            store=QuoteStore(d)
            result=calculate(store,["bitcoin"],now)
            self.assertFalse(result["official_enabled"])
            self.assertIsNone(result["analysis"]["crypto:bitcoin"]["market_score"])
            for i in range(96):
                at=now-timedelta(minutes=15*i)
                store.append([Quote("crypto:bitcoin","SEK",Decimal("100"),at-timedelta(seconds=1),at,"coingecko")])
            result=calculate(store,["bitcoin"],now)
            self.assertEqual(result["analysis"]["crypto:bitcoin"]["market_score"],50)
            self.assertEqual(result["analysis"]["crypto:bitcoin"]["risk_score"],0)
            self.assertEqual(len(result["analysis"]["crypto:bitcoin"]["signals"]),8)
            self.assertEqual(result["status"],"scheduled")
