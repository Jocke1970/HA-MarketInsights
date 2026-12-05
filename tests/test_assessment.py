import unittest
from datetime import datetime, timedelta, timezone
from custom_components.market_insights.analysis.series import PriceSeries
from custom_components.market_insights.analysis.assessment import assess

class AssessmentTests(unittest.TestCase):
    now = datetime(2026,12,6,12,tzinfo=timezone.utc)
    def series(self, values, interval=15, lag=0):
        times=tuple(self.now-timedelta(minutes=lag+(len(values)-1-i)*interval) for i in range(len(values)))
        return PriceSeries(tuple(values),times,0,interval)

    def test_flat(self):
        a=assess(self.series([100]*96),self.now)
        self.assertEqual((a.market_score,a.risk_score,a.direction,a.risk_level),(50,0,"neutral","low"))
    def test_up_and_down(self):
        up=assess(self.series([100+i*.2 for i in range(96)]),self.now)
        down=assess(self.series([120-i*.2 for i in range(96)]),self.now)
        self.assertGreater(up.market_score,50)
        self.assertLess(down.market_score,50)
    def test_risk_independent(self):
        calm=assess(self.series([100]*96),self.now)
        wild=assess(self.series([100 if i%2 else 115 for i in range(96)]),self.now)
        self.assertGreater(wild.risk_score,calm.risk_score)
        self.assertEqual(wild.risk_level,"high")
        self.assertTrue(0<=wild.market_score<=100)
    def test_warmup(self):
        for n in (0,49,50,95):
            a=assess(self.series([100]*n),self.now)
            self.assertIsNone(a.market_score)
            self.assertIsNone(a.risk_score)
    def test_stale_future(self):
        for lag in (15,-1):
            self.assertEqual(assess(self.series([100]*96,lag=lag),self.now).status,"stale_or_future")
    def test_interval(self):
        self.assertEqual(assess(self.series([100]*96,30),self.now).status,"unsupported_interval")
    def test_explanation(self):
        a=assess(self.series([100+i for i in range(96)]),self.now)
        self.assertAlmostEqual(sum(c.weight for c in a.market_components),1)
        self.assertAlmostEqual(sum(c.weight for c in a.risk_components),1)
        self.assertAlmostEqual(sum(c.contribution for c in a.market_components),a.market_score,places=2)
    def test_gap(self):
        s=self.series([100]*96)
        broken=PriceSeries(s.closes,s.timestamps[:1]+(s.timestamps[1]+timedelta(seconds=1),)+s.timestamps[2:],1,15)
        self.assertEqual(assess(broken,self.now).status,"invalid_series")
