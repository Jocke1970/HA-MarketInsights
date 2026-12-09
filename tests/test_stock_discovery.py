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
        self.assertEqual(b.status,"ok")
        self.assertIn("AMD",[r["id"] for r in b.rows])

class MemoryStore:
    def __init__(self,data=None,fail_at=None):
        self.data=data
        self.fail_at=fail_at
        self.saves=0
    async def async_save(self,data):
        from copy import deepcopy
        self.saves+=1
        if self.saves==self.fail_at:
            raise OSError("disk")
        self.data=deepcopy(data)
    async def async_load(self):
        from copy import deepcopy
        return deepcopy(self.data)

class CacheClient:
    def __init__(self,fail=False):
        self.calls=[]
        self.fail=fail
    async def discovery_quote(self,symbol):
        self.calls.append(symbol)
        if self.fail:
            raise ValueError("provider")
        return payload(symbol)

class PersistentDiscoveryTests(unittest.IsolatedAsyncioTestCase):
    async def make(self,store,client=None):
        c=StockDiscovery(client or CacheClient())
        c.persistence=store
        await c.restore()
        return c

    async def test_complete_restart_and_filtered_read(self):
        store=MemoryStore()
        a=await self.make(store)
        for _ in range(8):
            await a.refresh([],NOW)
        b=await self.make(store)
        self.assertEqual(a.snapshot([],NOW),b.snapshot([],NOW))
        self.assertEqual(b.snapshot([],NOW)["freshness"],"current")
        self.assertEqual(len(b.snapshot(["AMD"],NOW)["candidates"]),7)
        await b.refresh([],NOW)
        self.assertEqual(b.client.calls,[])
        self.assertEqual(len(b.snapshot([],NOW)["candidates"]),8)

    async def test_legacy_migration(self):
        store=MemoryStore({"day":"2026-12-07","attempted":1,"pending":["INTC"]})
        a=await self.make(store)
        self.assertEqual(store.data["schema"],2)
        await a.refresh([],NOW)
        self.assertEqual(a.client.calls,["INTC"])
        self.assertEqual(a.status,"partial")
        self.assertEqual(a.rows[0]["id"],"INTC")
        self.assertEqual(a.errors["restart"],"legacy_reservation")

    async def test_reservation_failure_blocks_provider(self):
        a=await self.make(MemoryStore(fail_at=1))
        await a.refresh([],NOW)
        await a.refresh([],NOW)
        self.assertEqual(a.client.calls,[])
        self.assertEqual(a.status,"storage_error")

    async def test_result_write_failure_preserves_reservation(self):
        store=MemoryStore(fail_at=2)
        a=await self.make(store)
        await a.refresh([],NOW)
        self.assertEqual(a.status,"storage_error")
        self.assertEqual(a.client.calls,["AMD"])
        b=await self.make(store)
        for _ in range(7):
            await b.refresh([],NOW)
        self.assertNotIn("AMD",b.client.calls)
        self.assertEqual(b.attempted,8)
        self.assertEqual(b.status,"partial")
        self.assertEqual(b.errors["AMD"],"interrupted")
        self.assertEqual(len(b.rows),7)

    async def test_final_reservation_restart_finalizes_partial(self):
        store=MemoryStore(fail_at=16)
        a=await self.make(store)
        for _ in range(8):
            await a.refresh([],NOW)
        b=await self.make(store)
        self.assertEqual(b.status,"partial")
        self.assertEqual(len(b.rows),7)
        await b.refresh([],NOW)
        self.assertEqual(b.client.calls,[])

    async def test_rollover_keeps_last_result_on_failure(self):
        from datetime import timedelta
        store=MemoryStore()
        a=await self.make(store)
        for _ in range(8):
            await a.refresh([],NOW)
        tomorrow=NOW+timedelta(days=1)
        self.assertEqual(a.snapshot([],tomorrow)["freshness"],"stale")
        a.client=CacheClient(fail=True)
        await a.refresh([],tomorrow)
        snap=a.snapshot([],tomorrow)
        self.assertEqual(snap["scan_status"],"scanning")
        self.assertEqual(snap["result_day"],"2026-12-07")
        self.assertEqual(len(snap["candidates"]),8)
        for _ in range(7):
            await a.refresh([],tomorrow)
        b=await self.make(store)
        snap=b.snapshot([],tomorrow)
        self.assertEqual(snap["scan_status"],"unavailable")
        self.assertEqual(snap["status"],"stale")
        self.assertEqual(len(snap["candidates"]),8)
        self.assertEqual(b.snapshot([],NOW+timedelta(days=6))["freshness"],"stale")

    async def test_watched_exclusions_persist_empty_scan(self):
        from custom_components.market_insights.stock_discovery import UNIVERSE
        store=MemoryStore()
        a=await self.make(store)
        await a.refresh(UNIVERSE,NOW)
        b=await self.make(store)
        await b.refresh([],NOW)
        self.assertEqual(b.status,"empty")
        self.assertEqual(b.client.calls,[])

    async def test_corrupt_rows_fail_closed(self):
        store=MemoryStore()
        a=await self.make(store)
        await a.refresh([],NOW)
        store.data["scan_rows"][0]["score"]=999
        b=await self.make(store)
        self.assertEqual(b.status,"storage_error")
        self.assertEqual(b.attempted,8)
        self.assertEqual(b.rows,[])

    async def test_cancel_after_reservation_never_retries(self):
        import asyncio
        class CancelClient(CacheClient):
            async def discovery_quote(self,symbol):
                self.calls.append(symbol)
                raise asyncio.CancelledError
        store=MemoryStore()
        a=await self.make(store,CancelClient())
        with self.assertRaises(asyncio.CancelledError):
            await a.refresh([],NOW)
        b=await self.make(store)
        await b.refresh([],NOW)
        self.assertEqual(b.client.calls,["INTC"])
        self.assertEqual(b.errors["AMD"],"interrupted")
        self.assertEqual(b.attempted,2)

    async def test_provider_stop_scan_persists_terminal_state(self):
        class StopError(Exception):
            stop_scan=True
        class StopClient(CacheClient):
            async def discovery_quote(self,symbol):
                self.calls.append(symbol)
                raise StopError()
        store=MemoryStore()
        a=await self.make(store,StopClient())
        await a.refresh([],NOW)
        b=await self.make(store)
        await b.refresh([],NOW)
        self.assertEqual(b.client.calls,[])
        self.assertEqual(b.status,"unavailable")
        self.assertEqual(b.attempted,1)

    async def test_restore_finalization_save_failure_not_published(self):
        store=MemoryStore(fail_at=16)
        a=await self.make(store)
        for _ in range(8):
            await a.refresh([],NOW)
        store.fail_at=17
        b=await self.make(store)
        self.assertEqual(b.status,"storage_error")
        self.assertEqual(b.snapshot([],NOW)["freshness"],"missing")
        self.assertIsNone(b.snapshot([],NOW)["result_day"])
        self.assertEqual(b.rows,[])
        await b.refresh([],NOW)
        self.assertEqual(b.client.calls,[])

    async def test_missed_weekday_detected_before_next_close(self):
        from datetime import timedelta
        a=await self.make(MemoryStore())
        for _ in range(8):
            await a.refresh([],NOW)
        self.assertEqual(a.snapshot([],NOW+timedelta(days=1,hours=-8))["freshness"],"current")
        self.assertEqual(a.snapshot([],NOW+timedelta(days=2,hours=-8))["freshness"],"stale")
