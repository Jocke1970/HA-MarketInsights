import unittest
from copy import deepcopy
from custom_components.market_insights.myportfolio_registry import apply_change, validate_snapshot

class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.blank={'schema':1,'revision':0,'instruments':[]}
        self.item={'instrument_id':'equity:XNAS:DEMO','kind':'equity','symbol':'DEMO','name':'Example','currency':'USD','exchange_mic':'XNGS','isin':None,'provider_symbol':'DEMO','source':'easy_stock','active':True}
        self.req={'expected_revision':0,'reviewed':True,'instrument':self.item}
    def test_isolated_revision_idempotency_deactivation_and_restart(self):
        baseline=deepcopy(self.blank)
        state,changed=apply_change(self.blank,self.req)
        self.assertTrue(changed);self.assertEqual(self.blank,baseline);self.assertEqual(state['revision'],1)
        self.assertEqual(validate_snapshot(deepcopy(state)),state)
        req={**self.req,'expected_revision':1}
        self.assertEqual(apply_change(state,req),(state,False))
        off={**req,'instrument':{**self.item,'active':False}}
        result,changed=apply_change(state,off)
        self.assertTrue(changed);self.assertFalse(result['instruments'][0]['active']);self.assertEqual(result['revision'],2)
        with self.assertRaises(RuntimeError):apply_change(result,req)
    def test_reject_private_financial_fields_and_unconfirmed_changes(self):
        for forbidden in ('quantity','balance','price','transactions','api_key','account'):
            with self.assertRaises(ValueError):apply_change(self.blank,{**self.req,'instrument':{**self.item,forbidden:'private'}})
        for reviewed in (False,1,None):
            with self.assertRaises(ValueError):apply_change(self.blank,{**self.req,'reviewed':reviewed})
    def test_distinct_markets_crypto_and_validation(self):
        a,_=apply_change(self.blank,self.req)
        uk={**self.item,'instrument_id':'equity:XLON:DEMO','exchange_mic':'XLON','currency':'GBP'}
        a,_=apply_change(a,{'expected_revision':1,'reviewed':True,'instrument':uk})
        self.assertEqual(len(a['instruments']),2)
        crypto={'instrument_id':'crypto:bitcoin','kind':'crypto','symbol':'BTC','name':'Bitcoin','currency':'USD','exchange_mic':None,'isin':None,'provider_symbol':'bitcoin','source':'coingecko','active':True}
        a,_=apply_change(a,{'expected_revision':2,'reviewed':True,'instrument':crypto})
        self.assertEqual(len(a['instruments']),3)
        with self.assertRaises(ValueError):apply_change(self.blank,{**self.req,'instrument':{**self.item,'instrument_id':'crypto:bitcoin'}})
        with self.assertRaises(ValueError):validate_snapshot({'schema':2,'revision':0,'instruments':[]})
        with self.assertRaises(ValueError):validate_snapshot({'schema':1,'revision':0,'instruments':[self.item,self.item]})
