import unittest
from custom_components.market_insights.stock_watchlist import normalize_stocks,active_symbols,stock_search_rows
from custom_components.market_insights.providers.twelve_parser import parse_quote
from datetime import datetime,timezone

class StockWatchTests(unittest.TestCase):
    def test_limit_and_identity(self):
        rows=[{"symbol":"AMD","name":"AMD"},{"symbol":"INTC","name":"Intel"}]
        self.assertEqual(len(active_symbols({"stock_watchlist":rows})),8)
        self.assertEqual(normalize_stocks(rows)["AMD"]["type"],"stock")
        with self.assertRaises(ValueError):
            normalize_stocks([{"symbol":"AAPL","name":"Apple"}])
    def test_search_filter(self):
        row={"symbol":"AMD","instrument_name":"AMD","mic_code":"XNAS","currency":"USD","instrument_type":"Common Stock"}
        self.assertEqual(len(stock_search_rows({"data":[row,{**row,"symbol":"IBM","mic_code":"XNYS"}]})),1)
    def test_quote_identity(self):
        payload={"symbol":"AMD","currency":"USD","mic_code":"XNAS","timestamp":1760000000,"close":"100"}
        now=datetime(2026,12,6,tzinfo=timezone.utc)
        self.assertEqual(parse_quote("AMD",payload,now,watch_stock=True).instrument_id,"equity:XNAS:AMD")
        with self.assertRaises(ValueError):
            parse_quote("AMD",{**payload,"mic_code":"XNYS"},now,watch_stock=True)

    def test_options_budget(self):
        from custom_components.market_insights.stock_watchlist import within_budget
        rows=[{"symbol":s,"name":s} for s in ["AMD","INTC","GOOG"]]
        self.assertFalse(within_budget({"stock_watchlist":rows}))
        self.assertTrue(within_budget({"stock_watchlist":rows,"twelve_symbols":["AAPL"]}))

    def test_real_amd_segment(self):
        row={"symbol":"AMD","instrument_name":"Advanced Micro Devices Inc.","exchange":"NASDAQ","mic_code":"XNGS","currency":"USD","instrument_type":"Common Stock"}
        result=stock_search_rows({"data":[row,{**row,"mic_code":"XMEX","currency":"MXN"}]})
        self.assertEqual(len(result),1)
        self.assertEqual(normalize_stocks(result)["AMD"]["mic_code"],"XNGS")
        payload={"symbol":"AMD","currency":"USD","mic_code":"XNGS","timestamp":1796417940,"close":"450.63000"}
        now=datetime(2026,12,6,tzinfo=timezone.utc)
        self.assertEqual(parse_quote("AMD",payload,now,watch_stock=True,expected_mic="XNGS").instrument_id,"equity:XNAS:AMD")
        with self.assertRaises(ValueError):
            parse_quote("AMD",payload,now,watch_stock=True,expected_mic="XNCM")
