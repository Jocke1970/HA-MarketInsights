import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from tempfile import TemporaryDirectory
from custom_components.market_insights.models import Quote
from custom_components.market_insights.storage import QuoteStore
from custom_components.market_insights.analysis.indicators import ema,rsi,macd,bollinger,max_drawdown_pct,return_pct
from custom_components.market_insights.analysis.series import build_series
from custom_components.market_insights.analysis.engine import analyze

class IndicatorsTests(unittest.TestCase):
    def test_warmup(self):
        self.assertIsNone(rsi([100]*14))
        self.assertIsNone(ema([100]*19,20))
        self.assertIsNone(macd([100]*33))
        self.assertIsNone(bollinger([100]*19))
    def test_constant(self):
        v=[100]*200
        self.assertEqual(rsi(v),50)
        self.assertEqual(ema(v,200),100)
        self.assertEqual(macd(v).histogram,0)
        self.assertEqual(bollinger(v).upper,100)
    def test_direction(self):
        self.assertEqual(rsi(list(range(1,30))),100)
        self.assertEqual(rsi(list(range(30,1,-1))),0)
        self.assertAlmostEqual(max_drawdown_pct([100,120,90,110]),25)
        self.assertAlmostEqual(return_pct([100,110]),10)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            ema([float("nan")],1)

class SeriesTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,5,15,0,tzinfo=timezone.utc)
    def quote(self,minutes,received_minutes=None,price="100"):
        observed=self.now+timedelta(minutes=minutes)
        received=self.now+timedelta(minutes=minutes if received_minutes is None else received_minutes)
        return Quote("crypto:bitcoin","SEK",Decimal(price),observed,received,"coingecko")
    def test_no_future_or_incomplete_bucket(self):
        s=build_series([self.quote(-29),self.quote(-14),self.quote(-1,1),self.quote(0)],self.now)
        self.assertEqual(s.closes,(100.0,100.0))
        self.assertEqual(s.timestamps[-1],self.now)
    def test_gap(self):
        s=build_series([self.quote(-44),self.quote(-14)],self.now)
        self.assertEqual(len(s.closes),1)
        self.assertEqual(s.missing_buckets,1)
        self.assertIsNone(analyze(s).rsi14)
    def test_as_of_storage(self):
        with TemporaryDirectory() as d:
            store=QuoteStore(d)
            store.append([self.quote(-29),self.quote(-14,1),self.quote(0)])
            q=store.history_as_of("crypto:bitcoin","SEK","coingecko",self.now-timedelta(hours=1),self.now)
            self.assertEqual(len(q),1)
    def test_latest_observation_in_bucket(self):
        s=build_series([self.quote(-14,price="100"),self.quote(-2,price="105")],self.now)
        self.assertEqual(s.closes,(105.0,))
