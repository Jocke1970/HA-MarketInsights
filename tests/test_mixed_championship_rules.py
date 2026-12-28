import unittest
from decimal import Decimal as D
from datetime import datetime, timedelta, timezone
from custom_components.market_insights.mixed_championship_rules import MixedRules, Participant, snapshot_configured_universe, opening_blockers

class MixedRulesTests(unittest.TestCase):
    def setUp(self):
        self.stock=Participant('equity:XSTO:VOLV-B','easy_stock','equity')
        self.us=Participant('equity:XNAS:AAPL','twelve_data','equity')
        self.crypto=Participant('crypto:bitcoin','coingecko','crypto')

    def test_strategies_start_with_cash_no_forced_allocation(self):
        rules=MixedRules((self.us,self.crypto,self.stock))
        self.assertEqual(rules.initial_state(),{'cash':D('10000.00'),'positions':()})
        self.assertEqual(rules,MixedRules(tuple(reversed(rules.universe))))

    def test_buy_hold_target_is_distinct_from_starting_cash(self):
        rules=MixedRules((self.us,self.crypto,self.stock))
        self.assertEqual(rules.buy_hold_target(),{'equity':D('7000.00'),'crypto':D('3000.00')})
        self.assertEqual(rules.initial_state(),{'cash':D('10000.00'),'positions':()})
        self.assertEqual(MixedRules((self.crypto,self.stock),D('100.01')).buy_hold_target(),
                         {'equity':D('70.00'),'crypto':D('30.01')})

    def test_buy_hold_equal_weight_by_class_and_rounding(self):
        rules=MixedRules((self.us,self.stock,Participant('equity:XNAS:NVDA','twelve_data','equity'),
                          self.crypto,Participant('crypto:ethereum','coingecko','crypto')))
        plan=rules.buy_hold_budgets()
        stocks=[p.amount_sek for p in plan if p.asset_class=='equity']
        crypto=[p.amount_sek for p in plan if p.asset_class=='crypto']
        self.assertEqual(stocks,[D('2333.34'),D('2333.33'),D('2333.33')])
        self.assertEqual(crypto,[D('1500.00'),D('1500.00')])
        self.assertEqual(sum(p.amount_sek for p in plan),D('10000.00'))
        self.assertEqual(plan,MixedRules(tuple(reversed(rules.universe))).buy_hold_budgets())

    def test_active_signals_are_equal_capped_and_unrestricted_by_class(self):
        rules=MixedRules((self.us,self.stock,self.crypto))
        ids=[self.us.instrument_id,self.crypto.instrument_id,self.stock.instrument_id]
        plan=rules.active_buy_budgets(D('10000.00'),D('10000.00'),ids,())
        self.assertEqual([x.amount_sek for x in plan],[D('2000.00')]*3)
        self.assertEqual(plan,rules.active_buy_budgets(D('10000.00'),D('10000.00'),list(reversed(ids)),()))
        plan=rules.active_buy_budgets(D('1000.01'),D('10000.00'),ids,())
        self.assertEqual([x.amount_sek for x in plan],[D('333.34'),D('333.34'),D('333.33')])
        self.assertEqual(sum(x.amount_sek for x in plan),D('1000.01'))
        self.assertEqual(rules.active_buy_budgets(D('100.00'),D('10000.00'),ids,()),())
        plan=rules.active_buy_budgets(D('10000.00'),D('10000.00'),ids,{self.stock.instrument_id})
        self.assertNotIn(self.stock.instrument_id,[x.instrument_id for x in plan])
        with self.assertRaises(ValueError): rules.active_buy_budgets(D('100.00'),D('100.00'),['crypto:unknown'],())
        with self.assertRaises(ValueError): rules.active_buy_budgets(D('10000.00'),D('1000.00'),ids,())

    def test_opening_requires_fresh_quote_verified_identity_open_market_and_fx(self):
        rules=MixedRules((self.us,self.crypto,self.stock))
        now=datetime(2027,1,4,15,0,tzinfo=timezone.utc)
        rows={p.instrument_id:{'source':p.source,'identity_verified':True,'tradable':True,
                              'conversion_ready':True,'observed_at':now-timedelta(minutes=1),
                              'received_at':now,'price_sek':D('100')} for p in rules.universe}
        self.assertEqual(opening_blockers(rules,rows,now),())
        rows[self.us.instrument_id]['tradable']=False
        self.assertIn((self.us.instrument_id,'market_not_confirmed_open'),opening_blockers(rules,rows,now))
        rows[self.us.instrument_id]['tradable']=True
        rows[self.us.instrument_id]['conversion_ready']=False
        self.assertIn((self.us.instrument_id,'sek_conversion_unavailable'),opening_blockers(rules,rows,now))
        rows[self.us.instrument_id]['conversion_ready']=True
        rows[self.crypto.instrument_id]['observed_at']=now-timedelta(minutes=31)
        self.assertIn((self.crypto.instrument_id,'stale_or_invalid_quote'),opening_blockers(rules,rows,now))
        rows[self.crypto.instrument_id]['observed_at']=now
        rows[self.stock.instrument_id]['identity_verified']=False
        self.assertIn((self.stock.instrument_id,'identity_unverified'),opening_blockers(rules,rows,now))
        rows[self.stock.instrument_id]['identity_verified']=True
        rows[self.stock.instrument_id]['received_at']=now+timedelta(seconds=1)
        self.assertIn((self.stock.instrument_id,'stale_or_invalid_quote'),opening_blockers(rules,rows,now))
        del rows[self.stock.instrument_id]
        self.assertIn((self.stock.instrument_id,'missing_or_mismatched_quote'),opening_blockers(rules,rows,now))

    def test_frozen_configuration_not_later_watchlist_changes(self):
        inputs=[self.crypto,self.stock]
        rules=MixedRules(inputs)
        inputs.append(self.us)
        self.assertEqual(len(rules.universe),2)

    def test_reject_duplicate_and_missing_asset_class(self):
        with self.assertRaises(ValueError):MixedRules((self.crypto,self.crypto,self.stock))
        with self.assertRaises(ValueError):MixedRules((self.crypto,))
        with self.assertRaises(ValueError):MixedRules((self.stock,self.us))

    def test_snapshot_only_enabled_us_and_swedish_stocks(self):
        opts={'twelve_key':'private-key','twelve_symbols':['AAPL','USD/SEK'],
              'international_enabled':True,'international_symbols':['VOLV-B.ST','SAP.DE']}
        rows=snapshot_configured_universe(opts,['bitcoin'])
        self.assertEqual({x.instrument_id for x in rows},
                         {'crypto:bitcoin','equity:XNAS:AAPL','equity:XSTO:VOLV-B'})
        opts['international_enabled']=False
        opts['twelve_key']=''
        self.assertEqual([x.instrument_id for x in snapshot_configured_universe(opts,['bitcoin'])],['crypto:bitcoin'])

    def test_reject_invalid_identity_and_funds(self):
        with self.assertRaises(ValueError):Participant('fx:USD:SEK','twelve_data','equity')
        with self.assertRaises(ValueError):Participant('crypto:','coingecko','crypto')
        with self.assertRaises(ValueError):MixedRules((self.crypto,self.stock),D('NaN'))
        with self.assertRaises(ValueError):MixedRules((self.crypto,self.stock),D('1.001'))

if __name__=='__main__':unittest.main()
