import unittest
from datetime import datetime,timezone
from custom_components.market_insights.providers.commodities import COMMODITIES,normalize

class CommodityTests(unittest.TestCase):
    def test_all_symbols(self):
        now=datetime.now(timezone.utc)
        self.assertEqual(len(COMMODITIES),8)
        for symbol,(name,unit) in COMMODITIES.items():
            row=normalize(symbol,"100",{"symbol":symbol,"currency":"USD","previous_close":80,"market_state":"REGULAR"},"sensor.test",now,now)
            self.assertEqual(row["price_unit"],unit)
            self.assertEqual(row["change_percent"],25)
            self.assertEqual(row["timestamp_kind"],"ha_state_update")
            self.assertNotIn("observed_at",row)
    def test_invalid_source(self):
        now=datetime.now(timezone.utc)
        for price,currency in [("unavailable","USD"),("-1","USD"),("100","SEK"),("NaN","USD")]:
            with self.assertRaises((ValueError,ArithmeticError)):
                normalize("CL=F",price,{"symbol":"CL=F","currency":currency,"previous_close":80},"sensor.test",now,now)
