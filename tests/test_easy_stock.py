import unittest
from datetime import datetime,timezone
from tempfile import TemporaryDirectory
from custom_components.market_insights.providers.easy_stock import normalize
from custom_components.market_insights.index_store import IndexStore

class EasyStockTests(unittest.TestCase):
    def test_external_snapshot(self):
        now=datetime(2026,12,6,12,tzinfo=timezone.utc)
        attrs={"symbol":"^OMX","currency":"SEK","previous_close":3362.48,"market_state":"CLOSED","price_is_live":False}
        row=normalize("^OMX","3359.21",attrs,"sensor.omx",now,now)
        self.assertEqual(row["market_state"],"CLOSED")
        self.assertAlmostEqual(row["change_percent"],-.09725,places=4)
        self.assertNotIn("observed_at",row)
        with TemporaryDirectory() as d:
            store=IndexStore(d)
            self.assertEqual(store.append_external([row]),1)
            self.assertEqual(store.append_external([row]),0)
        with self.assertRaises(ValueError):
            normalize("^GDAXI","3359.21",attrs,"sensor.omx",now,now)
