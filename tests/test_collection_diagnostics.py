import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from custom_components.market_insights.collection_diagnostics import CollectionDiagnostics,gap_window,failure_reason
from custom_components.market_insights.storage import QuoteStore
from custom_components.market_insights.models import Quote
from custom_components.market_insights.providers.client import ProviderError

NOW=datetime(2026,12,9,12,tzinfo=timezone.utc)

class CollectionDiagnosticsTests(unittest.TestCase):
    def test_exact_duplicate_evidence_and_no_ledger_mutation(self):
        with tempfile.TemporaryDirectory() as path:
            store=QuoteStore(path)
            a=Quote("crypto:bitcoin","SEK",Decimal("10"),NOW-timedelta(minutes=1),NOW,"coingecko")
            b=Quote(a.instrument_id,a.currency,Decimal("20"),a.observed_at,NOW+timedelta(seconds=5),a.source)
            self.assertEqual(store.append([a]),1)
            count,rows=store.append_with_outcomes([b])
            self.assertEqual(count,0)
            self.assertEqual(rows[0]["write"],"duplicate")
            self.assertNotEqual(rows[0]["received_at"],rows[0]["observed_at"])
            self.assertEqual(store.history_as_of(a.instrument_id,a.currency,a.source,NOW-timedelta(days=1),NOW+timedelta(minutes=1)),[a])

    def test_persistent_start_end_and_retention(self):
        with tempfile.TemporaryDirectory() as path:
            d=CollectionDiagnostics(path)
            d.record("old","p","poll_start",NOW-timedelta(days=8),{})
            d.record("a","p1","poll_start",NOW-timedelta(minutes=20),{"coins":["bitcoin"]})
            d.record("b","r","runtime_start",NOW-timedelta(minutes=1),{})
            d.record("b","p2","poll_end",NOW,{"status":"failed","reason":"rate_limit"})
            d=CollectionDiagnostics(path)
            rows=d.events(NOW-timedelta(days=9),NOW)
            self.assertEqual([r["kind"] for r in rows],["poll_start","runtime_start","poll_end"])
            self.assertEqual(rows[0]["runtime"],"a")
            self.assertEqual(rows[-1]["evidence"]["reason"],"rate_limit")

    def test_shared_missing_and_no_lookahead(self):
        with tempfile.TemporaryDirectory() as path:
            store=QuoteStore(path)
            for coin in ["bitcoin","ethereum"]:
                rows=[Quote("crypto:"+coin,"SEK",Decimal("10"),NOW-timedelta(minutes=15*i-1),NOW-timedelta(minutes=15*i-2),"coingecko") for i in range(1,97) if i!=10 and not (coin=="bitcoin" and i==5)]
                store.append(rows)
            store.append([Quote("crypto:bitcoin","SEK",Decimal("10"),NOW-timedelta(minutes=149),NOW+timedelta(minutes=1),"coingecko")])
            report=gap_window(store,["bitcoin","ethereum"],NOW)
            self.assertEqual(report["missing_counts"],{"bitcoin":2,"ethereum":1})
            self.assertEqual(report["shared_missing_buckets"],[{"start":(NOW-timedelta(minutes=150)).isoformat(),"end":(NOW-timedelta(minutes=135)).isoformat()}])

    def test_failure_codes_do_not_leak_payload(self):
        self.assertEqual(failure_reason(ProviderError("CoinGecko HTTP 429: rate limit reached"),"provider"),"rate_limit")
        self.assertEqual(failure_reason(ProviderError("secret details"),"provider"),"provider_error")
        self.assertEqual(failure_reason(OSError("secret path"),"quote_storage"),"storage")
