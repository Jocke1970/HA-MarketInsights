import unittest
from tempfile import TemporaryDirectory
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from custom_components.market_insights.storage import QuoteStore
from custom_components.market_insights.models import Quote
from custom_components.market_insights.preseason import calculate

class PreseasonTests(unittest.TestCase):
    def test_recorded_replay(self):
        start=datetime(2026,12,5,23,tzinfo=timezone.utc)
        with TemporaryDirectory() as d:
            store=QuoteStore(d)
            self.assertEqual(calculate(store,["bitcoin"],start)["status"],"scheduled")
            for i in range(-95,3):
                at=start+timedelta(minutes=15*i)
                store.append([Quote("crypto:bitcoin","SEK",Decimal(200+i),at-timedelta(seconds=1),at,"coingecko")])
            now=start+timedelta(minutes=45)
            result=calculate(store,["bitcoin"],now)
            self.assertEqual(result["status"],"active")
            self.assertEqual(len(result["standings"]),8)
            self.assertEqual(result["strategies"]["cash_only"]["equity"],10000)
            self.assertEqual(result,calculate(QuoteStore(d),["bitcoin"],now))
