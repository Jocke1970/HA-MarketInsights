import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from custom_components.market_insights.models import Quote
from custom_components.market_insights.providers.coingecko import parse_quotes

class QuoteTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 5, tzinfo=timezone.utc)

    def test_parse_and_freshness(self):
        quotes = parse_quotes({"bitcoin": {"sek": 500000, "last_updated_at": self.now.timestamp()}}, ["bitcoin"], "SEK", self.now)
        self.assertEqual(len(quotes), 1)
        self.assertEqual(quotes[0].price, Decimal("500000"))
        self.assertTrue(quotes[0].is_fresh(self.now, timedelta(minutes=15)))
        self.assertFalse(quotes[0].is_fresh(self.now + timedelta(minutes=16), timedelta(minutes=15)))

    def test_missing_timestamp(self):
        self.assertEqual(parse_quotes({"bitcoin": {"sek": 1}}, ["bitcoin"], "SEK", self.now), [])

    def test_invalid_price(self):
        with self.assertRaises(ValueError):
            Quote("btc", "SEK", Decimal("NaN"), self.now, self.now, "test")

    def test_future_quote(self):
        with self.assertRaises(ValueError):
            Quote("btc", "SEK", Decimal("1"), self.now + timedelta(seconds=1), self.now, "test")
