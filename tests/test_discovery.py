import unittest
from datetime import datetime,timezone,timedelta
from custom_components.market_insights.discovery import screen,DiscoveryCache,discovery_score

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

    def test_volume_cannot_reward_flat_or_falling_assets(self):
        for day,week in [(0,0),(-3,-8),(-15,45),(8,-2),(0,10),(10,0)]:
            self.assertEqual(discovery_score(day,week,0.01),discovery_score(day,week,2))
        self.assertEqual(discovery_score(0,0,2),50)
        self.assertLess(discovery_score(-3,-8,2),50)

    def test_confirmed_momentum_bonus_is_bounded(self):
        self.assertGreater(discovery_score(5,10,.15),discovery_score(5,10,.01))
        self.assertEqual(discovery_score(10,25,.15),100)
        self.assertEqual(discovery_score(100,250,10),100)
        self.assertEqual(discovery_score(-100,-250,10),10)
        self.assertEqual(discovery_score(10,0,10),75)
        self.assertEqual(discovery_score(-15,45,10),40)
        self.assertEqual(discovery_score(5,10,.15),72.5)

    def test_score_uses_same_market_snapshot(self):
        rows=screen([row("flat",price_change_percentage_24h_in_currency=0,price_change_percentage_7d_in_currency=0,total_volume=1e9),row("positive")],NOW)
        self.assertEqual([x["id"] for x in rows],["positive","flat"])
        self.assertEqual(rows[1]["score"],50)

    def test_method_version(self):
        self.assertEqual(DiscoveryCache(None).snapshot([])["method"],"momentum_turnover_v2")
