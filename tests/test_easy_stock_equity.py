import unittest
from datetime import datetime,timezone
from custom_components.market_insights.providers.easy_stock_equity import normalize_equity,completed_daily_history,select_source

NOW=datetime(2026,12,7,20,tzinfo=timezone.utc)
ATTRS={"symbol":"AMD","currency":"USD","long_name":"Advanced Micro Devices","previous_close":100,"market_state":"REGULAR"}
class EquityAdapterTests(unittest.TestCase):
    def test_snapshot_identity_and_timestamp(self):
        row=normalize_equity("AMD",105,ATTRS,"sensor.amd",NOW,NOW)
        self.assertAlmostEqual(row["change_percent"],5)
        self.assertNotIn("observed_at",row)
        self.assertEqual(row["identity_status"],"unverified_exchange_and_type")
        for attrs in ({**ATTRS,"currency":"EUR"},{**ATTRS,"symbol":"AMZN"},{**ATTRS,"previous_close":0}):
            with self.assertRaises(ValueError):
                normalize_equity("AMD",105,attrs,"sensor.amd",NOW,NOW)
    def test_daily_current_day_excluded(self):
        data={"symbol":"AMD","history":[["2026-12-07",105],["2026-12-04",100],["2026-12-03",99],["2026-12-04",100]]}
        result=completed_daily_history("AMD",data,NOW)
        self.assertEqual(result["points"],[{"date":"2026-12-03","close":99},{"date":"2026-12-04","close":100}])
        self.assertEqual(result["timeframe"],"1d")
        self.assertEqual(result["adjustment_status"],"unknown")
    def test_reject_bad_history(self):
        for rows in ([["2026-12-04",100],["2026-12-04",101]],[["2026-12-05",100]],[["2026-12-04",float("nan")]],None):
            with self.assertRaises(ValueError):
                completed_daily_history("AMD",{"symbol":"AMD","history":rows},NOW)
    def test_ambiguity(self):
        with self.assertRaises(ValueError):
            select_source("AMD",[{"symbol":"AMD"},{"symbol":"AMD"}])
        with self.assertRaises(ValueError):
            select_source("AMD",[])
