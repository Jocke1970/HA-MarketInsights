import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from custom_components.market_insights.models import Quote
from custom_components.market_insights.analysis.monitoring_window import select_window
from custom_components.market_insights.analysis.series import build_series
from custom_components.market_insights.analysis.signals import evaluate
from custom_components.market_insights.championship_readiness import validate_candidate

NOW = datetime(2026, 12, 20, 8, 5, tzinfo=timezone.utc)
END = NOW.replace(minute=0)

def quote(i, *, received=None, seconds=1, price="100"):
    observed = END - timedelta(minutes=15 * i, seconds=seconds)
    return Quote("crypto:bitcoin", "SEK", Decimal(price), observed,
                 received or observed, "coingecko")

class MonitoringWindowTests(unittest.TestCase):
    def test_exact_reported_gap_and_frozen_strategy_unchanged(self):
        # A missing 03:30–03:45 UTC bucket leaves 17 subsequent buckets
        # at the 08:00 UTC boundary (95 of the 96 original observations).
        rows = [quote(i) for i in range(500) if i != 17]
        window = select_window(rows, NOW)
        self.assertEqual(window.status, "degraded")
        self.assertEqual(len(window.points), 96)
        self.assertEqual(window.window_buckets, 97)
        self.assertEqual(window.points[0],quote(96))
        self.assertEqual(window.coverage, 96/97)
        self.assertEqual(window.missing_buckets,
                         (datetime(2026,12,20,3,30,tzinfo=timezone.utc),))
        self.assertEqual(window.contiguous_buckets, 17)
        self.assertTrue(all(q in rows for q in window.points))
        self.assertEqual(len(build_series(rows, NOW).closes), 17)
        self.assertTrue(all(s.action == "blocked" for s in evaluate(
            rows, "crypto:bitcoin", "SEK", "coingecko", NOW)
            if s.strategy != "cash_only"))
        validate_candidate()

    def test_full_and_sparse(self):
        rows = [quote(i) for i in range(500)]
        self.assertEqual(select_window(rows, NOW).status, "ready")
        self.assertEqual(len(select_window(rows, NOW).points), 96)
        for missing in ({5,6,7,8,9}, set(range(1,51,2))):
            w = select_window([q for i,q in enumerate(rows) if i not in missing], NOW)
            self.assertEqual(w.status, "insufficient_coverage")
        self.assertEqual(select_window(rows[:20], NOW).status, "warming_up")
        self.assertEqual(select_window(rows[1:], NOW).status, "stale_or_missing_latest")

    def test_no_future_or_incomplete_bucket_and_dedup(self):
        rows = [quote(i) for i in range(100) if i != 17]
        late = quote(17, received=NOW+timedelta(seconds=1))
        incomplete = Quote("crypto:bitcoin", "SEK", Decimal("99"), END, END, "coingecko")
        duplicate = quote(0, seconds=20, price="999")
        w = select_window(rows+[late,incomplete,duplicate], NOW)
        self.assertEqual(w.status, "degraded")
        self.assertEqual(len(w.points), 96)
        self.assertEqual(w.points[-1], rows[0])
        self.assertNotIn(late, w.points)
        self.assertNotIn(incomplete, w.points)
        self.assertEqual(select_window(rows+[late], NOW+timedelta(seconds=2)).status, "ready")

    def test_adaptive_horizon_and_old_quotes_excluded(self):
        for count in (0,1,4,8,16,24):
            missing=set(range(1,2*count,2))
            rows=[quote(i) for i in range(500) if i not in missing]
            w=select_window(rows,NOW)
            self.assertEqual(w.status,"degraded" if count else "ready")
            self.assertEqual(len(w.points),96)
            self.assertEqual(w.window_buckets,96+count)
            self.assertEqual(w.coverage,96/(96+count))
            self.assertEqual(len(w.missing_buckets),count)
            self.assertEqual(w.points[0],quote(95+count))
            self.assertEqual(w.points[-1],quote(0))
        w=select_window([quote(i) for i in range(500) if i not in range(1,50,2)],NOW)
        self.assertEqual(w.status,"insufficient_coverage")
        self.assertEqual(len(w.points),95)
        self.assertEqual(w.window_buckets,120)

    def test_short_outage_and_freshness_guards(self):
        for n in (1,2,3,4,5):
            w=select_window([quote(i) for i in range(130) if not 10<=i<10+n],NOW)
            self.assertEqual(w.status,"degraded" if n<=4 else "insufficient_coverage")
            self.assertEqual(w.max_gap,n)
        self.assertEqual(select_window([quote(i) for i in range(1,130)],NOW).status,
                         "stale_or_missing_latest")
