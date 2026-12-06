import unittest
from datetime import datetime,timezone
from tempfile import TemporaryDirectory
from custom_components.market_insights.providers.yahoo_parser import parse
from custom_components.market_insights.index_store import IndexStore

class YahooTests(unittest.TestCase):
    def test_identity_bars_and_dedup(self):
        now=datetime(2026,12,6,12,tzinfo=timezone.utc)
        meta={"symbol":"^OMX","instrumentType":"INDEX","currency":"SEK","exchangeName":"STO","regularMarketTime":1796402101,
              "regularMarketPrice":3359.21,"previousClose":3362.48,"exchangeTimezoneName":"Europe/Stockholm",
              "currentTradingPeriod":{"regular":{"start":1796371200,"end":1796401800}},"dataGranularity":"15m"}
        payload={"chart":{"result":[{"meta":meta,"timestamp":[1796371200,1796372100],"indicators":{"quote":[{"close":[3350,None]}]}}],"error":None}}
        q,a=parse("^OMX",payload,now)
        self.assertEqual(q.instrument_id,"index:^OMX")
        self.assertEqual(a["session_status"],"closed_weekend")
        self.assertEqual(len(a["chart_points"]),1)
        self.assertAlmostEqual(a["change_percent"],-0.09725,places=4)
        with TemporaryDirectory() as d:
            store=IndexStore(d)
            self.assertEqual(store.append({"^OMX":(q,a)}),1)
            self.assertEqual(store.append({"^OMX":(q,a)}),0)
        meta["instrumentType"]="ETF"
        with self.assertRaises(ValueError):
            parse("^OMX",payload,now)
