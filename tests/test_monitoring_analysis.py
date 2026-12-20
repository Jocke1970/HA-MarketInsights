import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from math import sin
from custom_components.market_insights.analysis.monitoring_analysis import monitor
from custom_components.market_insights.analysis.signals import evaluate
from custom_components.market_insights.preseason import calculate
from custom_components.market_insights.storage import QuoteStore
from test_monitoring_window import quote, NOW

def fixture(missing=(), pattern=lambda i: 100+0.12*(96-i)+sin(i/3)):
    return [quote(i, price=str(pattern(i))) for i in range(130) if i not in missing]

class MonitoringAnalysisTests(unittest.TestCase):
    def test_complete_matches_strict(self):
        for pattern in (lambda i: 100, lambda i: 100+(96-i)*.3,
                        lambda i: 150-(96-i)*.3,
                        lambda i: 100+sin(i/3)*2):
            rows=fixture(pattern=pattern)
            m=monitor(rows,NOW)
            strict=evaluate(rows,"crypto:bitcoin","SEK","coingecko",NOW)
            self.assertEqual(m["status"],"ready")
            self.assertEqual(m["market_score"],strict[0].market_score)
            self.assertEqual(m["risk_score"],strict[0].risk_score)
            self.assertEqual([x["action"] for x in m["signals"]],[x.action for x in strict[:5]])

    def test_gap_and_exact_momentum(self):
        for gap in (17,4,95):
            m=monitor(fixture({gap}),NOW)
            self.assertEqual(m["status"],"degraded")
            self.assertEqual(m["observations"],96)
            self.assertEqual(m["window_minutes"],1455)
            self.assertEqual(m["observation_completion"],1)
            self.assertEqual(m["coverage"],96/97)
            self.assertEqual(m["gap_spanning_move_count"],1)
            blocked={s["strategy"] for s in m["signals"] if s["action"]=="blocked"}
            self.assertEqual(blocked,{"combined","momentum"} if gap==4 else set())

    def test_fail_closed_and_risk(self):
        for gaps in ({0},{5,6,7,8,9},set(range(1,50,2))):
            m=monitor(fixture(gaps),NOW)
            self.assertTrue(all(s["action"]=="blocked" for s in m["signals"]))
            self.assertIsNone(m["market_score"])
        m=monitor(fixture({17},lambda i: 100 if i>17 else 80),NOW)
        self.assertGreater(m["indicators"]["largest_observed_move_pct"],20)
        self.assertGreaterEqual(m["risk_score"],55)

    def test_read_only_integration(self):
        with TemporaryDirectory() as d:
            store=QuoteStore(d)
            store.append(fixture({17}))
            baseline=calculate(store,["bitcoin"],NOW,analysis_only=True)
            result=baseline["analysis"]["crypto:bitcoin"]
            self.assertEqual(result["monitoring"]["observations"],96)
            self.assertTrue(all(s["action"]=="blocked" for s in result["signals"] if s["strategy"]!="cash_only"))
            with patch("custom_components.market_insights.preseason.monitor",side_effect=RuntimeError("test failure")):
                with self.assertLogs("custom_components.market_insights.preseason",level="ERROR"):
                    strict=calculate(store,["bitcoin"],NOW,analysis_only=True)
            del result["monitoring"]
            self.assertEqual(baseline,strict)
            watch=calculate(store,["ethereum"],NOW,watch_coins=["bitcoin"],analysis_only=True)
            self.assertTrue(watch["analysis"]["crypto:bitcoin"]["watch_only"])
            self.assertEqual(watch["analysis"]["crypto:bitcoin"]["monitoring"]["observations"],96)
