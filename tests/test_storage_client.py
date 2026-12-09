import io
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from custom_components.market_insights.models import Quote
from custom_components.market_insights.storage import QuoteStore
from custom_components.market_insights.providers.client import CoinGeckoClient, ProviderError

class StorageTests(unittest.TestCase):
    def test_persistence_and_duplicates(self):
        now = datetime.now(timezone.utc)
        q = Quote("crypto:bitcoin", "SEK", Decimal("500000.123456789"), now, now, "coingecko")
        with tempfile.TemporaryDirectory() as d:
            store = QuoteStore(d)
            self.assertEqual(store.append([q,q]), 1)
            store = QuoteStore(d)
            self.assertEqual(store.append([q]), 0)
            rows = store.history(q.instrument_id,q.currency,q.source,now,now+timedelta(seconds=1))
            self.assertEqual(rows[0][2], str(q.price))

class ClientTests(unittest.TestCase):
    def test_batch(self):
        def opener(request, timeout):
            self.assertIn("ids=bitcoin%2Cethereum", request.full_url)
            self.assertEqual(request.get_header("X-cg-demo-api-key"), "test")
            return io.BytesIO(b'{"bitcoin":{"sek":500000.123,"last_updated_at":1700000000},"ethereum":{"sek":20000,"last_updated_at":1700000000}}')
        quotes = CoinGeckoClient("test", opener).fetch(["bitcoin","ethereum"])
        self.assertEqual(len(quotes),2)
        self.assertEqual(quotes[0].price,Decimal("500000.123"))

    def test_empty(self):
        with self.assertRaises(ProviderError):
            CoinGeckoClient("test",lambda request,timeout: io.BytesIO(b'{}')).fetch(["bitcoin"])

class ReceiptStorageTests(unittest.TestCase):
    def test_insert_counts_ignore_journal_trigger_side_effects(self):
        now=datetime(2026,12,9,tzinfo=timezone.utc)
        q=Quote("crypto:bitcoin","SEK",Decimal("10"),now,now,"coingecko")
        with tempfile.TemporaryDirectory() as d:
            store=QuoteStore(d)
            self.assertEqual(store.append([q,q]),1)
            q2=Quote(q.instrument_id,q.currency,q.price,now+timedelta(seconds=1),now+timedelta(seconds=1),q.source)
            count,outcomes=store.append_with_outcomes([q,q2,q2])
            self.assertEqual(count,1)
            self.assertEqual([x["write"] for x in outcomes],["duplicate","inserted","duplicate"])
