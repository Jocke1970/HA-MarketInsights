import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from custom_components.market_insights.myportfolio_crypto_quotes import select_quotes

NOW = datetime(2026, 12, 30, 22, 15, tzinfo=timezone.utc)

def sensor(symbol='BTC-USD', price='49795.61', age=0, currency='USD'):
    return SimpleNamespace(entity_id='sensor.btc_usd', state=price,
        attributes={'symbol':symbol,'currency':currency,'unit_of_measurement':currency},
        last_updated=NOW-timedelta(seconds=age))

class CryptoQuoteTests(unittest.TestCase):
    def test_exact_known_symbol_and_unambiguous_source(self):
        result=select_quotes([sensor(),sensor('ZKJ-USD','0.0022267145')],NOW)
        self.assertEqual(result['crypto:bitcoin']['price'],'49795.61')
        self.assertEqual(result['crypto:polyhedra-network']['price'],'0.0022267145')
        self.assertEqual(select_quotes([sensor(),sensor()],NOW),{})
        self.assertEqual(select_quotes([sensor('BTC-EUR')],NOW),{})

    def test_invalid_stale_and_future_observations_are_ignored(self):
        for item in (sensor(age=2701),sensor(age=-1),sensor(price='unavailable'),
                     sensor(price='NaN'),sensor(price='0'),sensor(currency='SEK')):
            self.assertEqual(select_quotes([item],NOW),{})

if __name__ == '__main__':
    unittest.main()
