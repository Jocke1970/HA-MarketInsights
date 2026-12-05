import unittest
from datetime import datetime, timezone, timedelta
from custom_components.market_insights.providers.twelve_parser import parse_quote

class ForexRegressionTests(unittest.TestCase):
    def test_pair_without_currency_field(self):
        now=datetime(2026,12,5,tzinfo=timezone.utc)
        data={"symbol":"USD/SEK","currency_base":"US Dollar","currency_quote":"Swedish Krona","timestamp":int((now-timedelta(minutes=2)).timestamp()),"close":"10.42"}
        q=parse_quote("USD/SEK",data,now)
        self.assertEqual(q.instrument_id,"fx:USD:SEK")
        self.assertEqual(q.currency,"SEK")
        self.assertEqual(str(q.price),"10.42")
        with self.assertRaises(ValueError):
            parse_quote("EUR/SEK",data,now)
        data["currency"]="EUR"
        with self.assertRaises(ValueError):
            parse_quote("USD/SEK",data,now)
