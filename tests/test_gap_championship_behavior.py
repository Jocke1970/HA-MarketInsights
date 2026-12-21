"""Characterization of the frozen strict model; no competition rule changes."""
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from custom_components.market_insights.analysis.signals import evaluate, Action
from custom_components.market_insights.championship_incremental import ReplayState
from custom_components.market_insights.championship import Season
from custom_components.market_insights.models import Quote

BASE=datetime(2026,12,10,tzinfo=timezone.utc)
STEP=timedelta(minutes=15)
INSTRUMENT="crypto:bitcoin"
SOURCE="coingecko"

def quote(i):
    at=BASE+STEP*i+timedelta(minutes=1)
    return Quote(INSTRUMENT,"SEK",Decimal(1000+i),at,at,SOURCE)

def signals(quotes,at):
    return {s.strategy:s for s in evaluate(quotes,INSTRUMENT,"SEK",SOURCE,at)}

class ChampionshipGapCharacterization(unittest.TestCase):
    def test_strict_gap_blocks_until_96_complete_buckets(self):
        full=[quote(i) for i in range(-100,0)]
        self.assertNotEqual(signals(full,BASE)["buy_hold"].action,Action.BLOCKED)
        gap=[q for i,q in enumerate(full,start=-100) if i!=-1]
        for n in (1,2,20,95):
            samples=gap+[quote(i) for i in range(n)]
            result=signals(samples,BASE+n*STEP)
            self.assertEqual(result["buy_hold"].action,Action.BLOCKED)
            self.assertEqual(result["cash_only"].action,Action.HOLD)
        samples=gap+[quote(i) for i in range(96)]
        self.assertNotEqual(signals(samples,BASE+96*STEP)["buy_hold"].action,Action.BLOCKED)

    def test_prior_pending_intent_can_fill_while_new_signal_blocked(self):
        season=Season("gap_characterization",BASE,BASE+STEP*4,((INSTRUMENT,SOURCE),))
        state=ReplayState(season)
        state.histories[(INSTRUMENT,SOURCE)]=[quote(i) for i in range(-100,0)]
        first=state.step([])
        self.assertIn(("buy_hold",(INSTRUMENT,SOURCE)),state.pending)
        # Missing the completed bucket immediately preceding this tick:
        # receive a later, fresh quote after the first decision.
        later=Quote(INSTRUMENT,"SEK",Decimal("1000"),BASE+STEP,BASE+STEP,SOURCE)
        second=state.step([later])
        fill=[x for x in second["executions"] if x["strategy"]=="buy_hold"]
        self.assertEqual(len(fill),1)
        self.assertEqual(fill[0]["execution"]["status"],"filled")
        by_id={x["strategy"]:x for x in second["decisions"][0]["signals"]}
        # A prior pending intent can fill even though this tick's strict
        # analysis is blocked by the missing just-completed bucket.
        self.assertEqual(by_id["buy_hold"]["action"],Action.BLOCKED)

if __name__=="__main__":
    unittest.main()
