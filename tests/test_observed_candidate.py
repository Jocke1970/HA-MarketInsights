import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from custom_components.market_insights.analysis.observed_candidate import compare_candidate
from custom_components.market_insights.analysis.signals import evaluate,Action
from custom_components.market_insights.models import Quote

BASE=datetime(2026,12,10,tzinfo=timezone.utc)
STEP=timedelta(minutes=15)
def q(i):
    at=BASE+STEP*i+timedelta(minutes=1)
    return Quote("crypto:bitcoin","SEK",Decimal(1000+i),at,at,"coingecko")

class ObservedCandidateTests(unittest.TestCase):
    def test_strict_equivalence_without_gaps(self):
        rows=[q(i) for i in range(-96,0)]
        c=compare_candidate(rows,BASE)
        strict={s.strategy:s for s in evaluate(rows,"crypto:bitcoin","SEK","coingecko",BASE)}
        self.assertEqual(c["status"],"ready")
        self.assertEqual(c["market_score"],strict["combined"].market_score)
        self.assertEqual(c["risk_score"],strict["combined"].risk_score)
        self.assertEqual({s["strategy"]:s["action"] for s in c["signals"]},
                         {k:strict[k].action.value for k in ("combined","rsi","macd","momentum","trend")})
        self.assertFalse(c["execution_eligible"])
    def test_one_missing_latest_reference_still_analyzes(self):
        rows=[q(i) for i in range(-97,0) if i!=-5]
        c=compare_candidate(rows,BASE)
        strict={s.strategy:s for s in evaluate(rows,"crypto:bitcoin","SEK","coingecko",BASE)}
        self.assertEqual(c["status"],"degraded")
        self.assertEqual(c["observations"],96)
        self.assertEqual(c["missing_buckets"],1)
        self.assertTrue(all(s["action"]!="blocked" for s in c["signals"]))
        self.assertEqual(strict["combined"].action,Action.BLOCKED)
    def test_missing_latest_or_long_gap_blocks(self):
        rows=[q(i) for i in range(-110,0) if i!=-1]
        self.assertTrue(all(s["action"]=="blocked" for s in compare_candidate(rows,BASE)["signals"]))
        rows=[q(i) for i in range(-110,0) if i not in range(-20,-15)]
        self.assertTrue(all(s["action"]=="blocked" for s in compare_candidate(rows,BASE)["signals"]))
if __name__=="__main__":unittest.main()
