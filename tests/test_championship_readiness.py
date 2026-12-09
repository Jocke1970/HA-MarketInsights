import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copytree
from custom_components.market_insights.championship_readiness import (
    validate_candidate,readiness,rehearsal_season,rehearse,ROOT,START,END,UNIVERSE)
from custom_components.market_insights.championship_state import IncrementalChampionshipStore
from custom_components.market_insights.storage import QuoteStore
from custom_components.market_insights.backtest import replay
from custom_components.market_insights.championship import standings,period
from custom_components.market_insights.models import Quote

UTC_START=datetime(2026,12,31,23,tzinfo=timezone.utc)
COINS=[i.removeprefix("crypto:") for i,s in UNIVERSE]
STEP=timedelta(minutes=15)

class ChampionshipReadinessTests(unittest.TestCase):
    def test_candidate_exact_rules_and_boundary(self):
        season,digest=validate_candidate()
        self.assertEqual(len(digest),64)
        self.assertEqual(season.start,UTC_START)
        self.assertEqual(season.end,datetime(2027,12,31,23,tzinfo=timezone.utc))
        self.assertEqual(season.universe,UNIVERSE)
        self.assertEqual(len(season.rules()["strategies"]),8)
        self.assertEqual(season.policy.initial_cash,Decimal("10000"))
        self.assertEqual(season.policy.allocation_pct,Decimal("20"))
        self.assertEqual(season.policy.fee_bps,Decimal("10"))
        self.assertEqual(season.policy.spread_bps,Decimal("20"))
        self.assertEqual(season.policy.min_trade,Decimal("50"))
        self.assertEqual(period(season,"week",UTC_START).start,UTC_START)
        self.assertEqual(period(season,"week",UTC_START).end,datetime(2027,1,4,tzinfo=START.tzinfo))

    def test_source_change_with_unchanged_version_rejected(self):
        with TemporaryDirectory() as d:
            root=Path(d)/"integration"
            copytree(ROOT,root)
            with (root/"analysis/signals.py").open("a") as f:
                f.write("\n# unreviewed change\n")
            with self.assertRaisesRegex(ValueError,"Frozen source changed"):
                validate_candidate(root)

    def test_readiness_never_authorizes(self):
        candidate=validate_candidate()
        analysis={"crypto:"+c:{"status":"ready","quality":{"contiguous_buckets":96}} for c in COINS}
        for now,phase in ((UTC_START-timedelta(seconds=1),"scheduled"),(UTC_START,"active"),
                          (END,"ended")):
            r=readiness(now,COINS,15,analysis,candidate=candidate,storage_ready=True)
            self.assertEqual(r["calendar_status"],phase)
            self.assertTrue(r["data_ready_now"])
            self.assertFalse(r["official_enabled"])
            self.assertEqual(r["activation"],"locked")
            self.assertIn("ha_acceptance_required",r["blockers"])
        r=readiness(UTC_START,COINS[:-1]+["polyhedra-network"],30,{},candidate=candidate)
        self.assertIn("competition_universe_mismatch",r["blockers"])
        self.assertIn("poll_interval_not_15_minutes",r["blockers"])
        self.assertIn("current_data_not_ready",r["blockers"])
        self.assertIn("persistent_storage_unavailable",r["blockers"])

    def test_rehearsal_restart_boundary_and_no_official_writes(self):
        candidate=validate_candidate()
        official,_=candidate
        season=rehearsal_season(candidate)
        self.assertNotEqual(season.id,official.id)
        self.assertFalse(season.official)
        with TemporaryDirectory() as d:
            ledger=QuoteStore(d)
            rows=[]
            for n in range(-100,5):
                if n==3:
                    continue
                at=UTC_START+STEP*n
                for j,(instrument,source) in enumerate(UNIVERSE):
                    rows.append(Quote(instrument,"SEK",Decimal(300+n+j),at-timedelta(seconds=1),at,source))
            ledger.append(rows)
            self.assertIsNone(rehearse(d,ledger,UTC_START-timedelta(seconds=1),candidate=candidate))
            self.assertIsNone(rehearse(d,ledger,UTC_START,candidate=candidate))
            first=rehearse(d,ledger,UTC_START+STEP,candidate=candidate)
            self.assertTrue(all(r.snapshots[0].equity==Decimal("10000") for r in first.results))
            self.assertTrue(all(r.trade_count==0 for r in first.results))
            now=UTC_START+STEP*4
            second=rehearse(d,ledger,now,candidate=candidate)
            ref=replay(ledger.championship_input(UNIVERSE,UTC_START-STEP*500,now),UTC_START,now,UNIVERSE)
            self.assertEqual(second.input_digest,ref.input_digest)
            self.assertEqual(standings(season,second,"season",now),standings(season,ref,"season",now))
            self.assertEqual(second,rehearse(d,ledger,now,candidate=candidate))
            for actual,expected in zip(second.results,ref.results):
                self.assertEqual(actual.final,expected.final)
                self.assertEqual(actual.trade_count,len(expected.trades))
            self.assertFalse((Path(d)/"championship_state.sqlite3").exists())
            with self.assertRaisesRegex(ValueError,"Official"):
                IncrementalChampionshipStore(d).advance_from_store(official,ledger,now)

    def test_rehearsal_with_no_data_keeps_cash_and_blocks(self):
        candidate=validate_candidate()
        with TemporaryDirectory() as d:
            ledger=QuoteStore(d)
            report=rehearse(d,ledger,UTC_START+STEP*2,candidate=candidate)
            self.assertTrue(all(r.final.cash==Decimal("10000") and r.trade_count==0 for r in report.results))
            state=IncrementalChampionshipStore(Path(d)/"championship_rehearsal")
            event=state.evidence(rehearsal_season(candidate).id,UTC_START)
            self.assertTrue(all(s["action"]=="blocked" for row in event["decisions"] for s in row["signals"] if s["strategy"]!="cash_only"))
