import unittest
from datetime import datetime,timezone
from custom_components.market_insights.analysis.hybrid import daily_supplement
NOW=datetime(2026,12,7,20,tzinfo=timezone.utc)
class HybridTests(unittest.TestCase):
    def test_missing_source(self):
        class Adapter:
            def snapshot(self,symbol,now):
                raise ValueError("Missing source")
        result=daily_supplement("AMD",Adapter(),NOW)
        self.assertEqual(result["status"],"source_unavailable")
        self.assertNotIn("signals",result)
    def test_independent_daily_result(self):
        class Adapter:
            def snapshot(self,symbol,now):
                return {"quote":{"source_entity":"sensor.amd"},"history":{"symbol":symbol,"source":"easy_stock","currency":"USD","timeframe":"1d","points":[{"date":"2026-12-04","close":100}]}}
        result=daily_supplement("AMD",Adapter(),NOW)
        self.assertEqual(result["status"],"warming_up")
        self.assertEqual(result["source_entity"],"sensor.amd")
        self.assertEqual(result["timeframe"],"1d")
        self.assertNotIn("signals",result)
