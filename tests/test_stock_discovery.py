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

    async def test_daily_supplement_preserves_ranking(self):
        class Client:
            async def discovery_quote(self,symbol):
                return payload(symbol)
        class Adapter:
            def snapshot(self,symbol,now):
                if symbol!="AMD":
                    raise ValueError("Missing source")
                return {"quote":{"source_entity":"sensor.amd"},"history":{"symbol":symbol,"source":"easy_stock","currency":"USD","timeframe":"1d","points":[{"date":"2026-12-04","close":100}]}}
        baseline=StockDiscovery(Client())
        hybrid=StockDiscovery(Client(),Adapter())
        for _ in range(8):
            await baseline.refresh([],NOW)
            await hybrid.refresh([],NOW)
        a=baseline.snapshot([],NOW)["candidates"]
        b=hybrid.snapshot([],NOW)["candidates"]
        self.assertEqual([(r["id"],r["score"]) for r in a],[(r["id"],r["score"]) for r in b])
        self.assertEqual(next(r for r in b if r["id"]=="AMD")["daily_analysis"]["status"],"warming_up")
        self.assertEqual(next(r for r in b if r["id"]=="INTC")["daily_analysis"]["status"],"source_unavailable")
        self.assertEqual(hybrid.attempted,8)

    async def test_restart_keeps_reservations(self):
        class Store:
            data=None
            async def async_save(self,data):
                import copy
                self.data=copy.deepcopy(data)
            async def async_load(self):
                return self.data
        class Client:
            async def discovery_quote(self,symbol):
                return payload(symbol)
        store=Store()
        a=StockDiscovery(Client())
        a.persistence=store
        await a.refresh([],NOW)
        b=StockDiscovery(Client())
        b.persistence=store
        await b.restore()
        self.assertEqual(b.attempted,1)
        self.assertNotIn("AMD",b.pending)
        for _ in range(7):
            await b.refresh([],NOW)
        self.assertEqual(b.attempted,8)
        self.assertEqual(b.status,"partial")
        self.assertNotIn("AMD",[r["id"] for r in b.rows])
