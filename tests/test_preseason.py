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

    def test_persistent_runtime_and_catchup(self):
        from custom_components.market_insights.championship_state import IncrementalChampionshipStore
        start=datetime(2026,12,5,23,tzinfo=timezone.utc)
        now=start+timedelta(days=1,minutes=15)
        with TemporaryDirectory() as d:
            store=QuoteStore(d)
            state=IncrementalChampionshipStore(d)
            first=calculate(store,["bitcoin"],now,persistent=state)
            self.assertEqual(first["status"],"catching_up")
            self.assertEqual(first["as_of"],(start+timedelta(days=1)).isoformat(timespec="microseconds"))
            second=calculate(store,["bitcoin"],now,persistent=IncrementalChampionshipStore(d))
            ref=calculate(store,["bitcoin"],now)
            self.assertEqual(second["status"],"active")
            self.assertFalse(second["official_enabled"])
            for key in ("input_digest","quote_count","tables","strategies","standings"):
                self.assertEqual(second[key],ref[key])
            self.assertEqual(second["archived_periods"],2)
            watched=calculate(store,["bitcoin"],now,["ethereum"],state)
            self.assertEqual(watched["run_id"],second["run_id"])
            different=calculate(store,["ethereum"],now,persistent=state)
            self.assertNotEqual(different["run_id"],second["run_id"])
            self.assertEqual(len(state.archives(second["run_id"])),2)

    def test_analysis_only_no_leaderboard(self):
        with TemporaryDirectory() as d:
            now=datetime(2026,12,9,tzinfo=timezone.utc)
            result=calculate(QuoteStore(d),["bitcoin"],now,analysis_only=True)
            self.assertEqual(result["status"],"storage_error")
            self.assertEqual(result["standings"],[])
            self.assertIn("crypto:bitcoin",result["analysis"])
