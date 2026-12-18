import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from custom_components.market_insights.local_history import enabled_series, read_local_history
from custom_components.market_insights.models import Quote
from custom_components.market_insights.storage import QuoteStore


class LocalHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = QuoteStore(self.temp.name)
        self.now = datetime(2026, 12, 18, 19, 30, tzinfo=timezone.utc)

    def quote(self, at, price=100, instrument="crypto:bitcoin", currency="SEK",
              source="coingecko", received=None):
        return Quote(instrument, currency, Decimal(price), at, received or at, source)

    def history(self, hours=24):
        return read_local_history(self.store.path, "crypto:bitcoin", "SEK",
                                  "coingecko", hours, self.now)

    def test_native_enabled_series(self):
        options = {"twelve_key": "test", "twelve_symbols": ["USD/SEK", "AAPL"],
                   "stock_watchlist": [{"symbol": "AVGO", "name": "Broadcom", "mic_code": "XNGS"}]}
        self.assertEqual(enabled_series(["bitcoin", "pieverse"], options), {
            ("crypto:bitcoin", "SEK"): "coingecko",
            ("crypto:bitcoin", "USD"): "coingecko",
            ("crypto:pieverse", "SEK"): "coingecko",
            ("crypto:pieverse", "USD"): "coingecko",
            ("fx:USD:SEK", "SEK"): "twelve_data",
            ("equity:XNAS:AAPL", "USD"): "twelve_data",
            ("equity:XNAS:AAPL", "SEK"): "twelve_data",
            ("equity:XNAS:AVGO", "USD"): "twelve_data",
            ("equity:XNAS:AVGO", "SEK"): "twelve_data",
        })
        self.assertEqual(enabled_series(["bitcoin"], {"twelve_key": " "}),
                         {("crypto:bitcoin", "SEK"): "coingecko", ("crypto:bitcoin", "USD"): "coingecko"})

    def test_boundaries_identity_receipt_and_read_only(self):
        start = self.now - timedelta(hours=24)
        first = self.quote(start, 100)
        second = self.quote(start + timedelta(minutes=15), 105)
        last = self.quote(self.now, 110)
        self.store.append([
            self.quote(start - timedelta(microseconds=1)), first, second, last,
            self.quote(self.now + timedelta(seconds=1)),
            self.quote(start + timedelta(minutes=30), received=self.now + timedelta(seconds=1)),
            self.quote(start, currency="USD"), self.quote(start, source="other"),
            self.quote(start, instrument="crypto:ethereum"),
        ])
        before = self.store.path.read_bytes()
        result = self.history()
        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual(result["resolution"], "observed")
        self.assertEqual(result["sample_count"], 3)
        self.assertEqual(result["point_count"], 3)
        self.assertEqual(result["first_observed_at"], start.isoformat())
        self.assertEqual(result["last_observed_at"], self.now.isoformat())
        self.assertEqual([p["v"] for p in result["points"]], [100, 105, 110])
        self.assertEqual(result["points"][1]["received_at"], second.received_at.isoformat())
        self.assertEqual(QuoteStore(self.temp.name).history(
            "crypto:bitcoin", "SEK", "coingecko", start, self.now + timedelta(seconds=1))[0][2], "100")

    def test_hourly_projection_keeps_actual_timestamps_and_gaps(self):
        start = self.now - timedelta(days=20)
        a = start.replace(minute=5)
        b = a + timedelta(minutes=37)
        c = b + timedelta(hours=4)
        self.store.append([self.quote(a, 100), self.quote(b, 101), self.quote(c, 102)])
        result = self.history(720)
        self.assertEqual(result["resolution"], "last_per_utc_hour")
        self.assertEqual(result["sample_count"], 3)
        self.assertEqual(result["point_count"], 2)
        self.assertEqual(result["first_observed_at"], a.isoformat())
        self.assertEqual([p["t"] for p in result["points"]], [b.isoformat(), c.isoformat()])
        self.assertEqual([p["v"] for p in result["points"]], [101, 102])
        self.assertEqual(result["last_observed_at"], c.isoformat())

    def test_empty_invalid_range_and_missing_db(self):
        result = self.history(8760)
        self.assertEqual((result["sample_count"], result["points"]), (0, []))
        self.assertIsNone(result["first_observed_at"])
        self.assertIsNone(result["last_observed_at"])
        for hours in (0, -24, 25, 10000, 24.0, True):
            with self.subTest(hours=hours), self.assertRaises(ValueError):
                self.history(hours)
        missing = Path(self.temp.name) / "missing.sqlite3"
        with self.assertRaises(sqlite3.Error):
            read_local_history(missing, "crypto:bitcoin", "SEK", "coingecko", 24, self.now)
        self.assertFalse(missing.exists())

    def test_budget_limit_fails_instead_of_truncating(self):
        self.store.append([self.quote(self.now - timedelta(minutes=i)) for i in range(3)])
        with patch("custom_components.market_insights.local_history.MAX_ROWS", 2):
            with self.assertRaisesRegex(ValueError, "row limit"):
                self.history()

    def test_full_year_sampled_history_and_isolated_usd_cache(self):
        # Non-hour-aligned window: partial boundary hours can be occupied.
        # Compare actual occupied UTC buckets, not a naive hours-minus-gaps count.
        from custom_components.market_insights.chart_currency import ChartCurrencyStore
        start = self.now - timedelta(days=365)
        expected = 365 * 96
        timestamps = [start + timedelta(minutes=15*i) for i in range(expected)
                      if not 11000 <= i < 11008]
        primary = [self.quote(t, 100 + i % 10) for i, t in enumerate(timestamps)]
        usd = [self.quote(t, 10 + i % 10, currency="USD") for i, t in enumerate(timestamps)]
        self.store.append(primary)
        before = self.store.path.read_bytes()
        cache = ChartCurrencyStore(self.temp.name)
        self.assertEqual(cache.append(primary + usd), len(timestamps))
        self.assertEqual(cache.append(primary + usd), 0)
        expected_points = {}
        for t in timestamps:
            expected_points[t.replace(minute=0, second=0, microsecond=0)] = t.isoformat()
        for path, currency in ((self.store.path, "SEK"), (cache.path, "USD")):
            result = read_local_history(path, "crypto:bitcoin", currency, "coingecko", 8760, self.now, 15)
            self.assertEqual(result["sample_count"], expected - 8)
            self.assertEqual(result["coverage"]["expected"], expected)
            self.assertEqual(result["coverage"]["observed"], expected - 8)
            self.assertEqual(result["point_count"], len(expected_points))
            self.assertEqual([p["t"] for p in result["points"]], list(expected_points.values()))
        self.assertEqual(self.store.path.read_bytes(), before)


class LocalHistoryAPITests(unittest.IsolatedAsyncioTestCase):
    async def test_authenticated_adapter_validates_before_reading(self):
        # The integration's other unit tests also run without Home Assistant.
        import importlib
        import sys
        from types import ModuleType, SimpleNamespace

        class View:
            def json(self, data, status_code=200):
                return status_code, data

        fake_http = ModuleType("homeassistant.components.http")
        fake_http.HomeAssistantView = View
        with patch.dict(sys.modules, {"homeassistant.components.http": fake_http}):
            module = importlib.import_module("custom_components.market_insights.local_history_api")
        view = module.LocalHistoryView()
        self.assertTrue(view.requires_auth)
        calls = []
        runtime = SimpleNamespace(store=SimpleNamespace(path="ledger"), all_coins=["bitcoin"])
        entry = SimpleNamespace(state=SimpleNamespace(value="loaded"), runtime_data=runtime, options={})

        async def executor(fn, *args):
            calls.append(args)
            return {"points": []}

        hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda _: [entry]),
                               async_add_executor_job=executor)

        def req(**query):
            return SimpleNamespace(app={"hass": hass}, query=query)

        for query in (
            {"instrument_id": "crypto:ethereum", "currency": "SEK", "hours": "24"},
            {"instrument_id": "crypto:bitcoin", "currency": "EUR", "hours": "24"},
            {"instrument_id": "crypto:bitcoin", "currency": "SEK", "hours": "25"},
            {"instrument_id": "crypto:bitcoin", "currency": "SEK"},
        ):
            status, _ = await view.get(req(**query))
            self.assertEqual(status, 400)
        self.assertEqual(calls, [])
        status, _ = await view.get(req(instrument_id="crypto:bitcoin", currency="SEK", hours="24"))
        self.assertEqual(status, 200)
        self.assertEqual(calls[0][:5], ("ledger", "crypto:bitcoin", "SEK", "coingecko", 24))
        # No fallback to primary ledger for USD if chart currency storage failed.
        status, _ = await view.get(req(instrument_id="crypto:bitcoin", currency="USD", hours="24"))
        self.assertEqual(status, 503)
        self.assertEqual(len(calls), 1)
        runtime.chart_currency = SimpleNamespace(path="usd-cache")
        runtime.collection_interval = timedelta(minutes=15)
        status, _ = await view.get(req(instrument_id="crypto:bitcoin", currency="USD", hours="24"))
        self.assertEqual(status, 200)
        self.assertEqual(calls[-1][:5], ("usd-cache", "crypto:bitcoin", "USD", "coingecko", 24))
        self.assertEqual(calls[-1][-1], 15)
        entry.options = {"twelve_key": "test", "twelve_symbols": ["AAPL"]}
        status, _ = await view.get(req(instrument_id="equity:XNAS:AAPL", currency="SEK", hours="24"))
        self.assertEqual(status, 400)
        entry.options["twelve_symbols"].append("USD/SEK")
        status, _ = await view.get(req(instrument_id="equity:XNAS:AAPL", currency="SEK", hours="24"))
        self.assertEqual(status, 200)
        self.assertEqual(calls[-1][:5], ("ledger", "equity:XNAS:AAPL", "SEK", "twelve_data", 24))
        entry.state.value = "not_loaded"
        status, _ = await view.get(req(instrument_id="crypto:bitcoin", currency="SEK", hours="24"))
        self.assertEqual(status, 503)
        self.assertEqual(len(calls), 3)
