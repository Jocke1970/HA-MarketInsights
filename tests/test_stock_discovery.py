import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from custom_components.market_insights.stock_discovery import StockDiscovery,parse_candidate
NY=ZoneInfo("America/New_York")
NOW=datetime(2026,12,7,17,tzinfo=NY)
def payload(symbol="AMD"):
    return {"symbol":symbol,"name":symbol,"mic_code":"XNGS","currency":"USD","is_market_open":False,"timestamp":int(NOW.replace(hour=15,minute=59).timestamp()),"close":"105","previous_close":"100","low":"104","high":"106"}
class StockDiscoveryTests(unittest.IsolatedAsyncioTestCase):
    def test_identity_and_score(self):
        self.assertEqual(parse_candidate("AMD",payload(),NOW)["score"],100)
        for changes in ({"mic_code":"XMEX"},{"is_market_open":True},{"currency":"EUR"},{"timestamp":1}):
            with self.assertRaises(ValueError):
                parse_candidate("AMD",{**payload(),**changes},NOW)
    async def test_one_per_cycle_and_exclusion(self):
        class Client:
            async def discovery_quote(self,symbol):
                return payload(symbol)
        c=StockDiscovery(Client())
        await c.refresh(["AMD"],NOW)
        self.assertEqual(c.attempted,1)
        self.assertEqual(c.status,"scanning")
        for _ in range(6):
            await c.refresh(["AMD"],NOW)
        self.assertEqual(c.attempted,7)
        self.assertEqual(c.status,"ok")
        await c.refresh([],NOW)
        self.assertEqual(c.attempted,7)
        self.assertNotIn("AMD",[r["id"] for r in c.snapshot([],NOW)["candidates"]])
    async def test_no_preclose(self):
        c=StockDiscovery(None)
        await c.refresh([],NOW.replace(hour=12))
        self.assertEqual(c.attempted,0)
