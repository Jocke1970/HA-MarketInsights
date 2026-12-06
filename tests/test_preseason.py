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

    def test_watchlist_does_not_change_competition(self):
        start=datetime(2026,12,5,23,tzinfo=timezone.utc)
        now=start+timedelta(hours=1)
        with TemporaryDirectory() as d:
            store=QuoteStore(d)
            for i in range(-95,4):
                at=start+timedelta(minutes=15*i)
                store.append([Quote("crypto:bitcoin","SEK",Decimal(200+i),at-timedelta(seconds=1),at,"coingecko"),
                              Quote("crypto:polyhedra-network","SEK",Decimal(300-i),at-timedelta(seconds=1),at,"coingecko")])
            baseline=calculate(store,["bitcoin"],now)
            watched=calculate(store,["bitcoin"],now,["polyhedra-network"])
            self.assertTrue(watched["analysis"]["crypto:polyhedra-network"]["watch_only"])
            self.assertEqual([s["strategy"] for s in watched["analysis"]["crypto:polyhedra-network"]["signals"]],["combined","rsi","macd","momentum","trend"])
            for key in ("input_digest","quote_count","tables","strategies","standings"):
                self.assertEqual(baseline[key],watched[key])
