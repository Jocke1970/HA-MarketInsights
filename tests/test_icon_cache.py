import unittest
from custom_components.market_insights.icon_cache import safe_url,valid_png
class IconTests(unittest.TestCase):
    def test_urls(self):
        self.assertTrue(safe_url("https://coin-images.coingecko.com/coins/images/1/small/bitcoin.png?1"))
        for url in ["http://assets.coingecko.com/a.png","https://assets.coingecko.com.evil/a.png","https://assets.coingecko.com/a.svg","https://user@assets.coingecko.com/a.png"]:
            self.assertFalse(safe_url(url))
    def test_png(self):
        self.assertFalse(valid_png(b"<svg/>"))
        self.assertFalse(valid_png(b"x"*131073))
