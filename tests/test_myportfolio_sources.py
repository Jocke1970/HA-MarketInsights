import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from custom_components.market_insights.myportfolio_sources import fingerprint,valid_source,daily_history,price_text

NOW=datetime(2026,12,24,12,tzinfo=timezone.utc)
INSTRUMENT={'instrument_id':'equity:XNAS:DEMO','kind':'equity','symbol':'DEMO','name':'Example','currency':'USD','exchange_mic':'XNGS','isin':None,'provider_symbol':'DEMO','source':'easy_stock','active':True}
class SourceTests(unittest.TestCase):
    def test_candidate_gating_and_metadata_fingerprint(self):
        candidate={'symbol_match':'provider_symbol','currency':{'status':'matches'},'isin':{'status':'unverified'},'exchange_mic':{'status':'unverified'},'instrument_type':{'status':'unverified'},'quote_status':'fresh'}
        self.assertTrue(valid_source(INSTRUMENT,candidate))
        self.assertFalse(valid_source({**INSTRUMENT,'active':False},candidate))
        self.assertFalse(valid_source(INSTRUMENT,{**candidate,'quote_status':'stale'}))
        self.assertFalse(valid_source(INSTRUMENT,{**candidate,'isin':{'status':'conflict'}}))
        self.assertNotEqual(fingerprint(INSTRUMENT),fingerprint({**INSTRUMENT,'currency':'SEK'}))
        for v in ('NaN','Infinity','-1','0','1e30','unavailable'):
            self.assertIsNone(price_text(v))
        self.assertEqual(price_text('12.3'),'12.3')
    def test_daily_cache_is_bounded_completed_and_no_mutation(self):
        cache=[['2026-12-22',12],['2026-12-23',13],['2026-12-24',14]]
        c=SimpleNamespace(symbol='DEMO',data={'currency':'USD'},_history=cache,last_update_success=True)
        result=daily_history(INSTRUMENT,[c],NOW)
        self.assertEqual(result['status'],'available');self.assertEqual(len(result['points']),2)
        self.assertEqual(result['adjustment_status'],'unknown');self.assertEqual(result['identity_status'],'user_confirmed_unverified');self.assertEqual(len(cache),3)
        self.assertEqual(daily_history(INSTRUMENT,[c,c],NOW)['status'],'ambiguous_cache')
        self.assertEqual(daily_history({**INSTRUMENT,'exchange_mic':None},[c],NOW)['status'],'exchange_timezone_unknown')
        bad=SimpleNamespace(symbol='DEMO',data={'currency':'USD'},_history=[['2026-12-23',12],['2026-12-23',13]],last_update_success=True)
        self.assertEqual(daily_history(INSTRUMENT,[bad],NOW)['status'],'invalid_cache')
