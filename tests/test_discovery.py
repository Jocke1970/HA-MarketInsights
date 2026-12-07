import unittest
from datetime import datetime,timezone,timedelta
from custom_components.market_insights.discovery import screen,DiscoveryCache

NOW=datetime(2026,12,6,18,tzinfo=timezone.utc)
def row(coin="example",**kw):
    return {"id":coin,"name":"Example","symbol":"EX","market_cap":1e9,"total_volume":1e8,"current_price":10,"market_cap_rank":20,"price_change_percentage_24h_in_currency":5,"price_change_percentage_7d_in_currency":10,"last_updated":NOW.isoformat(),**kw}

class DiscoveryTests(unittest.IsolatedAsyncioTestCase):
    def test_filters(self):
        rows=screen([row(),row("tether"),row("bad",total_volume=1),row("old",last_updated=(NOW-timedelta(days=1)).isoformat()),row("wrapped",name="Wrapped Example")],NOW)
        self.assertEqual([r["id"] for r in rows],["example"])
        self.assertGreater(rows[0]["score"],50)
    def test_order_and_missing(self):
        rows=screen([row("a"),row("b",price_change_percentage_24h_in_currency=20),row("c",market_cap=None)],NOW)
        self.assertEqual([r["id"] for r in rows],["b","a"])
    async def test_cache(self):
        class Client:
            calls=0
            async def discovery_markets(self):
                self.calls+=1
                return [row(last_updated=datetime.now(timezone.utc).isoformat())]
            async def discovery_trending(self):
                return {"coins":[{"item":{"id":"example"}}]}
        client=Client()
        c=DiscoveryCache(client)
        await c.refresh()
        await c.refresh()
        self.assertEqual(client.calls,1)
        self.assertTrue(c.snapshot([])["candidates"][0]["trending"])
        self.assertEqual(c.snapshot(["example"])["candidates"],[])

        expired=c.snapshot([],datetime.now(timezone.utc)+timedelta(hours=8))
        self.assertEqual(expired["status"],"stale")
        self.assertEqual(expired["trending_status"],"stale")
        self.assertFalse(expired["candidates"][0]["trending"])

    def test_observed_stable_and_gold_tokens(self):
        rows=[row("ripple-usd",symbol="RLUSD"),row("unknown-u",name="United Stables",symbol="U"),row("pax-gold",symbol="PAXG"),row("tether-gold",symbol="XAUT"),row()]
        self.assertEqual([x["id"] for x in screen(rows,NOW)],["example"])
