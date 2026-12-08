import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from custom_components.market_insights.models import Quote
from custom_components.market_insights.analysis.quality import window_quality
from custom_components.market_insights.analysis.series import build_series

NOW=datetime(2026,12,7,18,6,tzinfo=timezone.utc)
END=NOW.replace(minute=0)
def quote(i,received=None):
    observed=END-timedelta(minutes=15*i,seconds=1)
    return Quote("crypto:bitcoin","SEK",Decimal("100"),observed,received or observed,"coingecko")

class QualityTests(unittest.TestCase):
    def test_one_gap_is_not_loss_of_history(self):
        rows=[quote(i) for i in range(96) if i!=3]
        q=window_quality(rows,NOW)
        self.assertEqual(q["observed_buckets"],95)
        self.assertEqual(q["contiguous_buckets"],3)
        self.assertEqual(q["internal_or_trailing_gaps"],1)
        self.assertEqual(q["status"],"data_gaps")
        self.assertEqual(len(build_series(rows,NOW).closes),3)
    def test_new_instrument_and_future_receipt(self):
        rows=[quote(0),quote(1),quote(2,NOW+timedelta(seconds=1))]
        q=window_quality(rows,NOW)
        self.assertEqual(q["observed_buckets"],2)
        self.assertEqual(q["unobserved_prefix_buckets"],94)
        self.assertEqual(q["status"],"warming_up")
    def test_missing_latest_bucket(self):
        q=window_quality([quote(i) for i in range(1,96)],NOW)
        self.assertFalse(q["latest_bucket_present"])
        self.assertEqual(q["contiguous_buckets"],0)
        self.assertEqual(q["status"],"data_gaps")
    def test_full_window(self):
        q=window_quality([quote(i) for i in range(96)],NOW)
        self.assertEqual(q["coverage"],1)
        self.assertEqual(q["status"],"complete")

    def test_recovery_bound(self):
        rows=[quote(i) for i in range(96) if i!=3]
        q=window_quality(rows,NOW)
        self.assertEqual(q["recovery_remaining_buckets"],93)
        self.assertEqual(datetime.fromisoformat(q["recovery_not_before"]),END+timedelta(minutes=93*15))
        self.assertIsNone(window_quality([quote(i) for i in range(96)],NOW)["recovery_not_before"])
