import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from custom_components.market_insights.models import Quote
from custom_components.market_insights.analysis.equity import assess_equity

class EquityTests(unittest.TestCase):
    def test_weekend_and_warmup(self):
        now=datetime(2026,12,6,18,tzinfo=timezone.utc)
        d=assess_equity([],now,False)
        self.assertEqual(d["status"],"warming_up")
        self.assertTrue(all(s["action"]=="blocked" for s in d["signals"]))
    def test_real_samples_only(self):
        start=datetime(2026,11,16,15,tzinfo=timezone.utc)
        quotes=[]
        for day in range(19):
            for i in range(13):
                t=start+timedelta(days=day,minutes=30*i)
                quotes.append(Quote("equity:XNAS:AAPL","USD",Decimal(100+len(quotes))/Decimal(10),t,t,"twelve_data"))
        now=datetime(2026,12,4,22,tzinfo=timezone.utc)
        result=assess_equity(quotes,now,False)
        self.assertEqual(result["status"],"ready")
        self.assertEqual(result["observations"],15*13)
        self.assertEqual(result["currency"],"USD")
        self.assertTrue(all(s["action"] in ("buy","sell","hold") for s in result["signals"]))
        self.assertEqual(assess_equity(quotes,now+timedelta(days=5),False)["status"],"stale")

    def test_sparse_session_blocks(self):
        start=datetime(2026,10,5,14,tzinfo=timezone.utc)
        quotes=[]
        for day in range(40):
            for i in range(6):
                t=start+timedelta(days=day,hours=i)
                quotes.append(Quote("equity:XNAS:AAPL","USD",Decimal(100+len(quotes)),t,t,"twelve_data"))
        result=assess_equity(quotes,datetime(2026,11,13,22,tzinfo=timezone.utc),False)
        self.assertGreaterEqual(result["observations"],96)
        self.assertEqual(result["status"],"insufficient_coverage")
        self.assertTrue(all(s["action"]=="blocked" for s in result["signals"]))
