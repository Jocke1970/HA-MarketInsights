import unittest
from datetime import datetime,timedelta,timezone
from custom_components.market_insights.market_registry import international_listing
from custom_components.market_insights.providers.international_equity import build_record
from custom_components.market_insights.analysis.swedish_daily import assess_swedish_daily

NOW=datetime(2026,12,21,9,tzinfo=timezone.utc)

def rows(count=60):
    days=[]
    day=NOW.date()-timedelta(days=1)
    while len(days)<count:
        if day.weekday()<5:
            days.append(day.isoformat())
        day-=timedelta(days=1)
    return [[d,100+i*.5] for i,d in enumerate(reversed(days))]

class SwedishDailyTests(unittest.TestCase):
    def setUp(self):
        self.listing=international_listing("SWED-A.ST")
        self.state=("130",{"symbol":"SWED-A.ST","currency":"SEK","previous_close":129,"market_state":"CLOSED"},"sensor.swed",NOW)

    def record(self,prices,states=None,now=NOW):
        return build_record(self.listing,[self.state] if states is None else states,
                            [("SWED-A.ST","SEK",prices)],now)

    def test_completed_closes_and_profile(self):
        r=self.record(rows()+[["2026-12-21",9999]])
        d=r["daily_signal_analysis"]
        self.assertEqual(d["status"],"ready")
        self.assertEqual(d["observations"],60)
        self.assertEqual(d["signal_at"],"2026-12-18")
        self.assertEqual(d["currency"],"SEK")
        self.assertTrue(d["simulation_only"])
        self.assertFalse(d["championship_eligible"])
        self.assertEqual(d["indicators"],r["daily_analysis"]["indicators"])
        self.assertEqual([x["strategy"] for x in d["signals"]],["combined","rsi","macd","momentum","trend"])
        self.assertEqual(d["signals"][1]["action"],"sell")
        self.assertEqual(d["signals"][-1]["action"],"buy")
        self.assertIsNone(d["indicators"]["ema200"])

    def test_blocks_and_gaps(self):
        prices=rows(70)
        for actual,states,now,status in [
            (rows(49),None,NOW,"warming_up"),
            (prices,None,NOW+timedelta(days=7),"stale"),
            (prices,[],NOW,"quote_unavailable"),
            (prices,[self.state,self.state],NOW,"source_unavailable"),
            (prices[:40]+prices[47:],None,NOW,"insufficient_coverage"),
            (prices[::2]+prices[-1:],None,NOW,"warming_up"),
        ]:
            with self.subTest(status=status):
                d=self.record(actual,states,now)["daily_signal_analysis"]
                self.assertEqual(d["status"],status)
                self.assertTrue(all(x["action"]=="blocked" for x in d["signals"]))
        d=self.record(prices[:58]+prices[59:])["daily_signal_analysis"]
        self.assertEqual(d["status"],"ready")
        self.assertEqual(d["unobserved_weekdays"],1)
        self.assertAlmostEqual(d["sample_coverage"],50/51)

    def test_strategy_rules(self):
        r=self.record(rows())
        base=r["daily_analysis"]
        for rsi,fast,slow,hist,mom,expected in [(55,105,100,1,3,"buy"),(55,95,100,-1,-3,"sell"),(50,100,100,0,0,"hold"),(75,105,100,1,3,"hold")]:
            with self.subTest(expected=expected):
                daily={**base,"indicators":{**base["indicators"],"rsi14":rsi,"ema20":fast,"ema50":slow,"macd":{"histogram":hist},"return_5_sessions_pct":mom}}
                d=assess_swedish_daily(self.listing,daily,r["history"],r["quote"],NOW)
                self.assertEqual(d["signals"][0]["action"],expected)

    def test_not_enabled_for_other_markets(self):
        l=international_listing("SAP.DE")
        self.assertNotIn("daily_signal_analysis",build_record(l,[],[],NOW))
        d=build_record(self.listing,[],[],NOW)["daily_signal_analysis"]
        self.assertEqual(d["status"],"source_unavailable")
