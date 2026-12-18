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
        entry.state.value = "not_loaded"
        status, _ = await view.get(req(instrument_id="crypto:bitcoin", currency="SEK", hours="24"))
        self.assertEqual(status, 503)
        self.assertEqual(len(calls), 1)
