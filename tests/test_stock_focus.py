import unittest
from custom_components.market_insights.analysis.stock_focus import attention

class StockFocusTests(unittest.TestCase):
    def test_symmetric_movement_attention(self):
        up=attention([100]*30+[110],"daily_close","2026-12-08",ready=True)
        down=attention([100]*30+[90],"daily_close","2026-12-08",ready=True)
        self.assertEqual(up["direction"],"up")
        self.assertEqual(down["direction"],"down")
        self.assertEqual(up["score"],down["score"])
        self.assertEqual(up["breakout"],"up")
        self.assertEqual(down["breakout"],"down")
        self.assertGreater(up["score"],60)
        self.assertEqual(up["coverage_weight_pct"],70)
        self.assertEqual(up["missing_features"],["volume","relative_strength"])
    def test_flat_and_invalid(self):
        self.assertEqual(attention([100]*31,"daily_close","2026-12-08",ready=True)["score"],0)
        for values,ready in (([100]*30,True),([100]*30+[float("nan")],True),([100]*31,False)):
            self.assertIsNone(attention(values,"daily_close",None,ready=ready)["score"])
    def test_profiles_and_coarse_score(self):
        v=[100]*30+[101]
        a=attention(v,"daily_close","2026-12-08",ready=True)
        b=attention(v,"sampled_30m","2026-12-09T15:00:00Z",ready=True)
        self.assertNotEqual(a["profile"],b["profile"])
        self.assertGreater(b["score"],a["score"])
        self.assertEqual(a["score"]%5,0)
        self.assertEqual(b["score"]%5,0)
