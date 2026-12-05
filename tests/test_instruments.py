import unittest
from custom_components.market_insights.instruments import CRYPTO, CANDIDATES, AssetClass
from custom_components.market_insights.const import COINS

class InstrumentTests(unittest.TestCase):
    def test_unique_ids(self):
        items = CRYPTO + CANDIDATES
        self.assertEqual(len(items), len({i.id for i in items}))

    def test_legacy_crypto_compatibility(self):
        self.assertEqual({i.id.split(":")[1]:i.symbol for i in CRYPTO}, COINS)

    def test_fx_currency(self):
        self.assertTrue(all(i.currency == "SEK" for i in CANDIDATES if i.asset_class == AssetClass.FX))
