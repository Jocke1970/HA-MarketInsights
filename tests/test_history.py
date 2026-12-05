import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from custom_components.market_insights.history import HistoryRequest
from custom_components.market_insights.providers.history import validate_demo, parse_history
from custom_components.market_insights.providers.client import ProviderError

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,5,tzinfo=timezone.utc)
        self.req = HistoryRequest("crypto:bitcoin","SEK",self.now-timedelta(days=7),self.now,"hourly")
    def test_validate(self):
        validate_demo(self.req,self.now)
        for days, interval in ((366,"daily"),(101,"hourly"),(7,"15m")):
            with self.assertRaises(ValueError):
                validate_demo(HistoryRequest("crypto:bitcoin","SEK",self.now-timedelta(days=days),self.now,interval),self.now)
    def test_sorted_unique_and_coverage(self):
        a,b = int(self.req.start.timestamp()*1000),int(self.now.timestamp()*1000)
        result = parse_history(self.req,{"prices":[[b,2],[a,1],[a,1]]},self.now)
        self.assertEqual([p.price for p in result.points],[Decimal(1),Decimal(2)])
        self.assertEqual(result.coverage,(self.req.start,self.now))
    def test_conflict_and_invalid(self):
        a=int(self.req.start.timestamp()*1000)
        for rows in ([[a,1],[a,2]],[[a,-1]],[]):
            with self.assertRaises(ProviderError):
                parse_history(self.req,{"prices":rows},self.now)
