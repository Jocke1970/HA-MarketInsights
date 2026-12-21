import unittest
from datetime import datetime, timezone
from custom_components.market_insights.swedish_watchlist import discover,search,configured_rows,updated_options
from custom_components.market_insights.market_registry import enabled_international,registry_snapshot,international_listing
from custom_components.market_insights.providers.international_equity import build_record
from custom_components.market_insights.daily_chart import enabled_daily_series
from custom_components.market_insights.stock_watchlist import active_symbols

class SwedishWatchlistTests(unittest.TestCase):
    def setUp(self):
        self.opts={"international_enabled":True,"international_symbols":["VOLV-B.ST","SAP.DE"],"stock_watchlist":[{"symbol":"AVGO","name":"Broadcom"}]}
        self.attrs={"symbol":"SAND.ST","currency":"SEK","instrument_name":"Sandvik","previous_close":200}
        self.rows=discover([self.attrs,{"symbol":"VOLV-B.ST","currency":"SEK"}])
    def test_discovery_and_search(self):
        self.assertEqual(search(self.rows,"Sandvik")[0]["id"],"SAND.ST")
        self.assertEqual(search(self.rows,"volv b")[0]["id"],"VOLV-B.ST")
        for bad in [{"symbol":"^OMX"},{"currency":"USD"},{"instrument_type":"ETF"},{"symbol":"SAND.DE"}]:
            self.assertEqual(discover([{**self.attrs,**bad}]),[])
        self.assertEqual(discover([self.attrs,self.attrs]),[])
        self.assertEqual(discover([self.attrs,{**self.attrs,"currency":"USD"}]),[])
    def test_add_and_remove_preserve_options(self):
        opts=updated_options(self.opts,"add","SAND.ST",self.rows)
        self.assertEqual([x.provider_symbol for x in enabled_international(opts)],["VOLV-B.ST","SAP.DE","SAND.ST"])
        self.assertEqual(active_symbols(opts),active_symbols(self.opts))
        self.assertEqual({r["id"] for r in configured_rows(opts)},{"VOLV-B.ST","SAND.ST"})
        self.assertIn(("equity:XSTO:SAND","SEK"),enabled_daily_series(opts))
        self.assertTrue(any(r["instrument_id"]=="equity:XSTO:SAND" and r["enabled"] for r in registry_snapshot(opts)["instruments"]))
        self.assertEqual(updated_options(opts,"remove","SAND.ST",[]),self.opts)
        for action,symbol,available in [("add","VOLV-B.ST",self.rows),("add","UNKNOWN.ST",[]),("remove","SAP.DE",[]),("add","^OMX",self.rows)]:
            with self.assertRaises(ValueError):updated_options(opts,action,symbol,available)
        with self.assertRaises(ValueError):updated_options({**self.opts,"international_enabled":False},"add","SAND.ST",self.rows)
    def test_capacity(self):
        opts={**self.opts,"international_symbols":["TEST"+str(i)+".ST" for i in range(20)]}
        with self.assertRaises(ValueError):updated_options(opts,"add","SAND.ST",self.rows)
    def test_collection_and_daily(self):
        listing=international_listing("SAND.ST")
        now=datetime(2026,12,21,12,tzinfo=timezone.utc)
        record=build_record(listing,[("201",self.attrs,"sensor.sand",now)],[("SAND.ST","SEK",[["2026-12-18",200]])],now)
        self.assertEqual(record["status"],"ok")
        self.assertEqual(record["daily_analysis"]["status"],"warming_up")
        self.assertEqual(record["history"]["currency"],"SEK")
        bad=build_record(listing,[("201",{**self.attrs,"instrument_type":"ETF"},"sensor.sand",now)],[("SAND.ST","SEK",[["2026-12-18",200]])],now)
        self.assertEqual(bad["status"],"invalid_source")
        self.assertIsNone(bad["history"])
