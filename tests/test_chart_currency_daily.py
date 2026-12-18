import importlib
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from custom_components.market_insights.chart_currency import ChartCurrencyStore
from custom_components.market_insights.daily_chart import enabled_daily_series, project_daily
from custom_components.market_insights.local_history import read_local_history
from custom_components.market_insights.models import Quote
from custom_components.market_insights.storage import QuoteStore


class CurrencyDailyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = QuoteStore(self.temp.name)
        self.now = datetime(2026, 12, 18, 19, 30, tzinfo=timezone.utc)

    def test_paired_usd_cache_is_separate_and_persistent(self):
        t = self.now - timedelta(minutes=15)
        def q(currency, price, receipt=t, source="coingecko", instrument="crypto:bitcoin"):
            return Quote(instrument, currency, Decimal(price), t, receipt, source)
        primary, usd = q("SEK", 100), q("USD", 10)
        self.store.append([primary])
        before = self.store.path.read_bytes()
        cache = ChartCurrencyStore(self.temp.name)
        self.assertEqual(cache.append([primary, usd, q("USD", 11, self.now),
                                       q("USD", 10, instrument="crypto:ethereum"),
                                       q("USD", 10, source="other")]), 1)
        self.assertEqual(cache.append([primary, q("USD", 99)]), 0)
        cache = ChartCurrencyStore(self.temp.name)
        result = read_local_history(cache.path, "crypto:bitcoin", "USD", "coingecko", 24, self.now, 15)
        self.assertEqual(result["storage"], "chart_currency")
        self.assertEqual(result["points"][0]["v"], 10)
        self.assertEqual(result["coverage"], {"basis": "utc_completed_buckets_current_cadence",
                         "interval_minutes": 15, "expected": 96, "observed": 1})
        self.assertEqual(self.store.path.read_bytes(), before)
        with sqlite3.connect(cache.path) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall(), [])

    def test_causal_fx_and_missing_coverage(self):
        at = self.now - timedelta(hours=4)
        def stock(t, received):
            return Quote("equity:XNAS:AAPL", "USD", Decimal(100), t, received, "twelve_data")
        def fx(t, received, value):
            return Quote("fx:USD:SEK", "SEK", Decimal(value), t, received, "twelve_data")
        self.store.append([
            stock(at, at + timedelta(minutes=1)),
            stock(at + timedelta(hours=2), at + timedelta(hours=2)),
            fx(at - timedelta(minutes=30), at - timedelta(minutes=20), 10),
            fx(at - timedelta(minutes=1), at + timedelta(minutes=2), 99),  # not yet known
            fx(at + timedelta(minutes=1), at + timedelta(minutes=1), 88),  # future observation
            fx(at + timedelta(hours=2, minutes=1), at + timedelta(hours=2, minutes=1), 77),
        ])
        before = self.store.path.read_bytes()
        result = read_local_history(self.store.path, "equity:XNAS:AAPL", "SEK", "twelve_data", 24, self.now)
        self.assertEqual(result["conversion"]["input_count"], 2)
        self.assertEqual(result["conversion"]["matched_count"], 1)
        self.assertEqual(result["points"][0]["v"], 1000)
        self.assertEqual(result["points"][0]["fx_rate"], 10)
        self.assertEqual(result["points"][0]["native_v"], 100)
        self.assertEqual(self.store.path.read_bytes(), before)

    def test_daily_allowlist_and_exchange_dates(self):
        options = {"twelve_key": "test", "twelve_symbols": ["AAPL"], "equity_mode": "hybrid",
                   "index_source": "easy_stock", "index_symbols": ["^N225"],
                   "international_enabled": True, "international_symbols": ["VOLV-B.ST"]}
        series = enabled_daily_series(options)
        self.assertEqual(set(series), {("equity:XNAS:AAPL", "USD"), ("index:^N225", "pts"),
                                      ("equity:XSTO:VOLV-B", "SEK")})
        us = series[("equity:XNAS:AAPL", "USD")]
        japan = series[("index:^N225", "pts")]
        # Monday UTC morning: Tokyo Monday, New York still Sunday.
        now = datetime(2026, 12, 21, 1, tzinfo=timezone.utc)
        rows = [["2026-12-17", 10], ["2026-12-18", 11], ["2026-12-21", 12]]
        for listing, currency in ((us, "USD"), (japan, "pts")):
            result = project_daily(listing, currency, rows, 720, now)
            self.assertEqual(result["points"], [{"date": "2026-12-17", "close": 10},
                                               {"date": "2026-12-18", "close": 11}])
            self.assertEqual(result["adjustment_status"], "unknown")
            self.assertEqual(result["coverage"]["observed"], 2)
        self.assertEqual(project_daily(us, "USD", rows, 720, now)["end_date_exclusive"], "2026-12-20")
        self.assertEqual(project_daily(japan, "pts", rows, 720, now)["end_date_exclusive"], "2026-12-21")
        self.assertEqual(enabled_daily_series({}), {})
        with self.assertRaises(ValueError):
            project_daily(us, "USD", rows + [["2026-12-18", 99]], 720, now)
        with self.assertRaises(ValueError):
            project_daily(us, "USD", [["2026-12-19", 99]], 720, now)


class DailyApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_daily_cache_identity_and_no_provider_call(self):
        class View:
            def json(self, data, status_code=200):
                return status_code, data

        fake_http = ModuleType("homeassistant.components.http")
        fake_http.HomeAssistantView = View
        registry = ModuleType("homeassistant.helpers.entity_registry")
        registry.async_get = lambda hass: SimpleNamespace(entities={"x": item})
        helper = ModuleType("homeassistant.helpers")
        helper.entity_registry = registry
        item = SimpleNamespace(platform="easy_stock", domain="sensor", disabled_by=None, entity_id="sensor.aapl")
        state = SimpleNamespace(attributes={"symbol": "AAPL", "currency": "USD"})
        cache = SimpleNamespace(symbol="AAPL", last_update_success=True, data={"currency": "USD"}, _history=[])
        entry = SimpleNamespace(state=SimpleNamespace(value="loaded"), runtime_data=object(),
                                options={"twelve_key": "x", "twelve_symbols": ["AAPL"], "equity_mode": "hybrid"})
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda _: [entry]),
                               states=SimpleNamespace(get=lambda _: state), data={"easy_stock": {"entry": cache}})
        with patch.dict(sys.modules, {"homeassistant.components.http": fake_http, "homeassistant.helpers": helper,
                                     "homeassistant.helpers.entity_registry": registry}):
            module = importlib.import_module("custom_components.market_insights.daily_chart_api")
            view = module.DailyChartView()
            self.assertTrue(view.requires_auth)
            req = SimpleNamespace(app={"hass": hass}, query={"instrument_id": "equity:XNAS:AAPL", "currency": "USD", "hours": "720"})
            self.assertEqual((await view.get(req))[0], 200)
            cache.data["currency"] = "SEK"
            self.assertEqual((await view.get(req))[0], 503)
            cache.data["currency"] = "USD"
            hass.data["easy_stock"]["duplicate"] = cache
            self.assertEqual((await view.get(req))[0], 503)
            req.query["currency"] = "SEK"
            self.assertEqual((await view.get(req))[0], 400)
