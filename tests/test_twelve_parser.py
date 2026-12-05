import unittest
from datetime import datetime, timezone
from custom_components.market_insights.providers.twelve_parser import parse_quote

class TwelveParserTests(unittest.TestCase):
    def test_completed_bar(self):
        now = datetime.now(timezone.utc)
        q = parse_quote("AAPL", {"symbol":"AAPL","currency":"USD","timestamp":int(now.timestamp())-120,"close":"200.12"}, now)
        self.assertEqual(q.instrument_id,"equity:XNAS:AAPL")
        self.assertLess(q.observed_at, now)
    def test_wrong_currency(self):
        with self.assertRaises(ValueError):
            parse_quote("AAPL", {"symbol":"AAPL","currency":"SEK","timestamp":1,"close":"200"}, datetime.now(timezone.utc))
    def test_unfinished_bar(self):
        now = datetime.now(timezone.utc)
        with self.assertRaises(ValueError):
            parse_quote("AAPL", {"symbol":"AAPL","currency":"USD","timestamp":int(now.timestamp()),"close":"200"}, now)
