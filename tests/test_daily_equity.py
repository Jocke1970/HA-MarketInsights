import unittest
from datetime import datetime,timedelta,timezone
from custom_components.market_insights.analysis.daily_equity import assess_daily

NOW=datetime(2026,12,7,20,tzinfo=timezone.utc)
def history(n,flat=False):
    day=NOW.date()-timedelta(days=1)
    dates=[]
    while len(dates)<n:
        if day.weekday()<5:
            dates.append(day.isoformat())
        day-=timedelta(days=1)
    return {"symbol":"AMD","source":"easy_stock","currency":"USD","timeframe":"1d",
            "points":[{"date":d,"close":100 if flat else 100+i} for i,d in enumerate(reversed(dates))]}
class DailyTests(unittest.TestCase):
    def test_ready_and_independent_ema200(self):
        a=assess_daily(history(50),NOW)
        self.assertEqual(a["status"],"ready")
        self.assertEqual(a["trend"],"bullish")
        self.assertEqual(a["indicators"]["rsi14"],100)
        self.assertIsNone(a["indicators"]["ema200"])
        self.assertFalse(a["ema200_ready"])
        self.assertTrue(assess_daily(history(200),NOW)["ema200_ready"])
    def test_flat(self):
        a=assess_daily(history(220,True),NOW)
        self.assertEqual(a["indicators"]["rsi14"],50)
        self.assertEqual(a["indicators"]["volatility_30_sessions_annualized_pct"],0)
        self.assertEqual(a["trend"],"mixed")
    def test_warmup_and_stale(self):
        self.assertEqual(assess_daily(history(10),NOW)["status"],"warming_up")
        self.assertEqual(assess_daily(history(50),NOW+timedelta(days=7))["status"],"stale")
        self.assertEqual(assess_daily(history(0),NOW)["observations"],0)
    def test_no_current_day_or_duplicate(self):
        for day in ("2026-12-07","2026-12-04"):
            h=history(50)
            h["points"].append({"date":day,"close":100})
            with self.assertRaises(ValueError):
                assess_daily(h,NOW)
    def test_returns_use_observed_sessions(self):
        a=assess_daily(history(61),NOW)
        self.assertAlmostEqual(a["indicators"]["return_60_sessions_pct"],60)
        self.assertFalse(a["calendar_verified"])
        self.assertEqual(a["unobserved_weekdays"],0)
