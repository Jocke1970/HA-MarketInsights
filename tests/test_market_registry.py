import unittest
from zoneinfo import ZoneInfo
from custom_components.market_insights.market_registry import (
    MARKETS,CAPABILITIES,INTERNATIONAL_CANDIDATES,registry_snapshot,metadata,
    session_metadata,index_listing,twelve_listing,commodity_listing,crypto_listing)
from custom_components.market_insights.providers.yahoo_parser import INDICES
from custom_components.market_insights.providers.commodities import COMMODITIES
from custom_components.market_insights.const import COINS

class MarketRegistryTests(unittest.TestCase):
    def test_market_metadata_and_references(self):
        for key,tz,currency,ref,mic in (
            ("US","America/New_York","USD","^GSPC","XNAS"),
            ("SE","Europe/Stockholm","SEK","^OMX","XSTO"),
            ("DE","Europe/Berlin","EUR","^GDAXI","XETR"),
            ("JP","Asia/Tokyo","JPY","^N225","XTKS")):
            market=MARKETS[key]
            self.assertEqual(market.timezone,ZoneInfo(tz).key)
            self.assertEqual(market.reference_currency,currency)
            self.assertEqual(market.reference_index,"index:"+ref)
            self.assertIn(mic,market.exchanges)
            self.assertFalse(market.calendar_verified)
            self.assertEqual(index_listing(ref).market_id,key)
        self.assertIsNone(index_listing("^N225").exchange_mic)

    def test_defaults_and_opt_in(self):
        snap=registry_snapshot({})
        self.assertEqual(snap["schema"],1)
        self.assertEqual({r["instrument_id"] for r in snap["instruments"] if r["enabled"]},
                         {"crypto:"+c for c in COINS})
        self.assertEqual(len(snap["instruments"]),len({r["instrument_id"] for r in snap["instruments"]}))
        self.assertTrue(all(not r["enabled"] for r in snap["instruments"] if r["candidate_only"]))
        opts={"index_source":"easy_stock","index_symbols":["^OMX","^N225"],
              "commodities_enabled":True,"commodity_symbols":["GC=F"],
              "twelve_key":"do-not-return","twelve_symbols":["AAPL","USD/SEK"],
              "equity_mode":"hybrid",
              "stock_watchlist":[{"symbol":"AMD","name":"AMD","mic_code":"XNGS"}],
              "watchlist":[{"id":"polyhedra-network","symbol":"ZKJ","name":"Polyhedra"}]}
        snap=registry_snapshot(opts)
        self.assertNotIn("do-not-return",str(snap))
        enabled={r["instrument_id"]:r for r in snap["instruments"] if r["enabled"]}
        self.assertIn("index:^OMX",enabled)
        self.assertIn("index:^N225",enabled)
        self.assertNotIn("index:^GDAXI",enabled)
        self.assertIn("commodity:GC=F",enabled)
        self.assertIn("fx:USD:SEK",enabled)
        self.assertEqual(enabled["equity:XNAS:AMD"]["exchange_mic"],"XNGS")
        self.assertEqual(enabled["equity:XNAS:AMD"]["supplements"][0]["daily_history"],"local_cache")
        self.assertEqual(enabled["crypto:polyhedra-network"]["role"],"watch_only")
        self.assertFalse(snap["official_championship_enabled"])

    def test_provider_only_sessions(self):
        for bad in (None,"UNKNOWN","regular","HALTED"):
            self.assertEqual(session_metadata("SE","easy_stock",provider_state=bad,source_ok=True)["market_session_state"],"unknown")
        self.assertEqual(session_metadata("SE","easy_stock",provider_state="CLOSED",source_ok=True)["market_session_state"],"closed")
        self.assertEqual(session_metadata("SE","easy_stock",provider_state="REGULAR",source_ok=False)["market_session_state"],"unknown")
        self.assertEqual(session_metadata("US","twelve_data",market_open=False,source_ok=True)["market_session_state"],"closed")
        self.assertEqual(session_metadata("US","twelve_data",market_open=0,source_ok=True)["market_session_state"],"unknown")
        self.assertEqual(session_metadata("US","twelve_data",market_open=True)["market_session_state"],"unknown")
        self.assertEqual(session_metadata("JP","yahoo_finance",provider_state="outside_reported_session",source_ok=True)["market_session_state"],"outside_reported_session")
        self.assertEqual(session_metadata("CRYPTO","coingecko")["market_session_basis"],"continuous_schedule")

    def test_existing_ids_and_capabilities(self):
        for symbol in INDICES:
            a=index_listing(symbol)
            self.assertEqual(a.instrument_id,"index:"+symbol)
            self.assertEqual(a.currency,INDICES[symbol][1])
            self.assertEqual(a.price_unit,"pts")
        for symbol in COMMODITIES:
            a=commodity_listing(symbol)
            self.assertEqual(a.instrument_id,"commodity:"+symbol)
            self.assertEqual(a.price_unit,COMMODITIES[symbol][1])
        self.assertEqual(twelve_listing("AAPL").instrument_id,"equity:XNAS:AAPL")
        self.assertEqual(twelve_listing("EUR/SEK").instrument_id,"fx:EUR:SEK")
        self.assertEqual(crypto_listing("bitcoin").instrument_id,"crypto:bitcoin")
        self.assertEqual(metadata(twelve_listing("AAPL"))["market_quote_currency"],"USD")
        self.assertFalse(CAPABILITIES["future_equity"].supported_now)
        self.assertTrue(all(c.candidate_only and c.currency==MARKETS[c.market_id].reference_currency for c in INTERNATIONAL_CANDIDATES))
        self.assertEqual(len(INTERNATIONAL_CANDIDATES),len({c.provider_symbol for c in INTERNATIONAL_CANDIDATES}))
