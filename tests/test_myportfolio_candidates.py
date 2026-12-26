import unittest
from datetime import datetime, timezone, timedelta
from custom_components.market_insights.myportfolio_candidates import candidates

NOW=datetime(2026,1,1,12,tzinfo=timezone.utc)
INSTRUMENT={'instrument_id':'equity:XNAS:DEMO','kind':'equity','symbol':'DEMO','name':'Example','currency':'USD','exchange_mic':'XNGS','isin':'US0000000000','provider_symbol':'DEMO','source':'easy_stock','active':True}
def row(entity='sensor.demo',symbol='DEMO',currency='USD',age=60,**attrs):
    return {'entity_id':entity,'state':'10','attributes':{'symbol':symbol,'currency':currency,'unit_of_measurement':currency,**attrs},'last_updated':NOW-timedelta(seconds=age)}

class CandidateTests(unittest.TestCase):
    def test_exact_metadata_is_not_identity_proof(self):
        c=candidates(INSTRUMENT,[row()],NOW)
        self.assertEqual(len(c['candidates']),1)
        a=c['candidates'][0]
        self.assertEqual(a['currency']['status'],'matches')
        self.assertEqual(a['isin']['status'],'unverified')
        self.assertEqual(a['exchange_mic']['status'],'unverified')
        self.assertEqual(a['instrument_type']['status'],'unverified')
        self.assertEqual(a['quote_status'],'fresh')
        self.assertEqual(a['timestamp_kind'],'ha_state_update_not_trade_time')
        self.assertTrue(a['user_confirmation_required']);self.assertFalse(c['auto_selection'])
    def test_ambiguity_conflicts_and_no_fuzzy_identity(self):
        c=candidates(INSTRUMENT,[row('sensor.one'),row('sensor.two',currency='EUR',exchange_mic='XLON',quote_type='ETF'),row('sensor.other',symbol='DEMOB')],NOW)
        self.assertTrue(c['ambiguous']);self.assertEqual(len(c['candidates']),2)
        b=c['candidates'][1]
        self.assertEqual(b['currency']['status'],'conflict');self.assertEqual(b['exchange_mic']['status'],'conflict');self.assertEqual(b['instrument_type']['status'],'conflict')
        us={**INSTRUMENT,'provider_symbol':'DEMO.ST'}
        self.assertEqual(candidates(us,[row(symbol='DEMO')],NOW)['candidates'],[])
    def test_stale_missing_price_future_timestamp_and_evidence(self):
        r=row(age=3000,isin='US0000000000',exchange_mic='XNGS',quote_type='EQUITY')
        c=candidates(INSTRUMENT,[r],NOW)['candidates'][0]
        self.assertEqual(c['quote_status'],'stale');self.assertEqual(c['isin']['status'],'matches');self.assertEqual(c['identity_status'],'unverified')
        r['last_updated']=NOW+timedelta(seconds=1)
        self.assertEqual(candidates(INSTRUMENT,[r],NOW)['candidates'][0]['quote_status'],'unknown_age')
        r['state']='unavailable';self.assertEqual(candidates(INSTRUMENT,[r],NOW)['candidates'][0]['quote_status'],'unavailable')
