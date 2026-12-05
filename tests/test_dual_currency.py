import unittest
from datetime import datetime, timezone
from custom_components.market_insights.providers.coingecko import parse_quotes

class DualCurrencyTests(unittest.TestCase):
    def test_same_payload_both_currencies(self):
        now=datetime(2026,12,5,tzinfo=timezone.utc)
        payload={"bitcoin":{"sek":450000,"usd":45000,"last_updated_at":int(now.timestamp())}}
        sek=parse_quotes(payload,["bitcoin"],"SEK",now)[0]
        usd=parse_quotes(payload,["bitcoin"],"USD",now)[0]
        self.assertEqual((sek.currency,usd.currency),("SEK","USD"))
        self.assertEqual(sek.observed_at,usd.observed_at)
        self.assertEqual(sek.received_at,usd.received_at)
        self.assertEqual(float(usd.price),45000)
    def test_missing_secondary_does_not_invent_price(self):
        now=datetime(2026,12,5,tzinfo=timezone.utc)
        payload={"bitcoin":{"sek":450000,"last_updated_at":int(now.timestamp())}}
        self.assertEqual(len(parse_quotes(payload,["bitcoin"],"SEK",now)),1)
        self.assertEqual(parse_quotes(payload,["bitcoin"],"USD",now),[])
