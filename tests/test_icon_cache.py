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

    def test_png_chunks(self):
        import struct,zlib
        def chunk(kind,data):
            return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))
        png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"\x00\xff\x00\x00"))+chunk(b"IEND",b"")
        self.assertTrue(valid_png(png))
        self.assertFalse(valid_png(png[:-1]))
        self.assertFalse(valid_png(png+b"x"))
        self.assertFalse(valid_png(png[:30]+bytes([png[30]^1])+png[31:]))

class IconBudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_attempt_even_on_failure(self):
        from tempfile import TemporaryDirectory
        from custom_components.market_insights.icon_cache import IconCache
        class Hass:
            async def async_add_executor_job(self,fn,*args):
                return fn(*args)
        with TemporaryDirectory() as d:
            cache=IconCache(d,None)
            calls=[]
            async def fail(hass,coin):
                calls.append(coin)
                raise OSError("failure")
            cache.fetch_one=fail
            await cache.ensure(Hass(),["bitcoin","ethereum"])
            self.assertEqual(calls,["bitcoin"])
            await cache.ensure(Hass(),["bitcoin","ethereum"])
            self.assertEqual(calls,["bitcoin","ethereum"])
