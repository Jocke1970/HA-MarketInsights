import sqlite3
import unittest
from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from tempfile import TemporaryDirectory
from unittest.mock import patch
from custom_components.market_insights.backtest import replay
from custom_components.market_insights.championship import Season,standings
from custom_components.market_insights.championship_state import IncrementalChampionshipStore
from custom_components.market_insights.championship_incremental import ReplayState
from custom_components.market_insights.models import Quote
from custom_components.market_insights.portfolio import Policy

START=datetime(2026,12,5,23,tzinfo=timezone.utc)
STEP=timedelta(minutes=15)
UNIVERSE=(("crypto:bitcoin","coingecko"),("crypto:ethereum","coingecko"))
SEASON=Season("preseason_test",START,START+STEP*20,UNIVERSE)

def quotes():
    rows=[]
    for i in range(-105,21):
        if i in (9,10,11,12):
            continue
        at=START+STEP*i
        for j,(instrument,source) in enumerate(UNIVERSE):
            # exact tick receipts plus intratick receipts; gaps and reversing trends
            price=Decimal(400+i if i<5 else 405-(i-5)*4)+j*100
            rows.append(Quote(instrument,"SEK",price,at-timedelta(seconds=1),at,source))
            if i>=0:
                rows.append(Quote(instrument,"SEK",price+1,at+timedelta(minutes=3),at+timedelta(minutes=4),source))
    return rows

class IncrementalTests(unittest.TestCase):
    def test_equivalence_at_every_cutoff_and_restart(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            for n in (1,2,4,8,12,15,20):
                end=START+STEP*n
                store=IncrementalChampionshipStore(d)
                actual=store.advance(SEASON,rows,end)
                expected=replay(rows,START,end,UNIVERSE)
                self.assertEqual(actual,expected)
                for kind in ("day","week","month","season"):
                    self.assertEqual(standings(SEASON,actual,kind,end),standings(SEASON,expected,kind,end))
                self.assertEqual(store.advance(SEASON,list(reversed(rows)),end),actual)
                if end<SEASON.end:
                    self.assertIsNone(store.evidence(SEASON.id,end))
                else:
                    self.assertEqual(store.evidence(SEASON.id,end)["decisions"],[])
            self.assertTrue(any(r.trades for r in actual.results))
            self.assertTrue(any(s.equity is None for r in actual.results for s in r.snapshots))
            evidence=store.evidence(SEASON.id,START)
            self.assertEqual(len(evidence["decisions"]),2)
            self.assertEqual(len(evidence["decisions"][0]["signals"]),8)
            self.assertTrue(evidence["receipts"])
            self.assertEqual(len(evidence["snapshots"]),8)

    def test_exact_boundary_receipt_preview_not_committed(self):
        rows=[q for q in quotes() if q.received_at<=START or q.received_at in (START+STEP,START+STEP*2)]
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            first=store.advance(SEASON,rows,START+STEP)
            second=store.advance(SEASON,rows,START+STEP*2)
            self.assertFalse(any(r.trades for r in first.results))
            self.assertTrue(any(r.trades for r in second.results))
            self.assertEqual(second,replay(rows,START,START+STEP*2,UNIVERSE))
            self.assertEqual(store.evidence(SEASON.id,START+STEP)["at"],(START+STEP).isoformat(timespec="microseconds"))

    def test_rules_and_official_lock(self):
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            store.advance(SEASON,[],START+STEP)
            with self.assertRaisesRegex(ValueError,"locked"):
                store.advance(replace(SEASON,policy=Policy(initial_cash=Decimal("20000"))),[],START+STEP*2)
            with self.assertRaisesRegex(ValueError,"Official"):
                store.advance(replace(SEASON,id="official",official=True),[],START+STEP)
            with self.assertRaises(ValueError):
                store.advance(SEASON,[],START)

    def test_late_backdated_receipt_rejected(self):
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            rows=quotes()
            first=store.advance(SEASON,rows,START+STEP)
            late=Quote(UNIVERSE[0][0],"SEK",Decimal(100),START-timedelta(seconds=5),START,UNIVERSE[0][1])
            with self.assertRaisesRegex(ValueError,"prefix changed"):
                store.advance(SEASON,rows+[late],START+STEP*2)
            self.assertEqual(store.advance(SEASON,rows,START+STEP),first)

    def test_failed_advance_rolls_back_all_intervals_and_state(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            first=store.advance(SEASON,rows,START+STEP)
            original=ReplayState.step
            def fail(state,receipts,**kwargs):
                if state.next_tick==START+STEP*2:
                    raise RuntimeError("injected crash")
                return original(state,receipts,**kwargs)
            with patch.object(ReplayState,"step",fail):
                with self.assertRaisesRegex(RuntimeError,"injected"):
                    store.advance(SEASON,rows,START+STEP*3)
            store=IncrementalChampionshipStore(d)
            self.assertIsNone(store.evidence(SEASON.id,START+STEP))
            self.assertEqual(store.advance(SEASON,rows,START+STEP),first)
            self.assertEqual(store.advance(SEASON,rows,START+STEP*3),replay(rows,START,START+STEP*3,UNIVERSE))

    def test_checkpoint_and_interval_corruption_fail_closed(self):
        for table,column in (("runs","state_digest"),("intervals","digest")):
            with self.subTest(table=table), TemporaryDirectory() as d:
                store=IncrementalChampionshipStore(d)
                store.advance(SEASON,[],START+STEP)
                with sqlite3.connect(store.path) as db:
                    db.execute("UPDATE "+table+" SET "+column+"='bad'")
                with self.assertRaisesRegex(ValueError,"Corrupt"):
                    store.advance(SEASON,[],START+STEP*2)

    def test_archive_boundary_and_seal(self):
        from custom_components.market_insights.championship import completed_standings
        season=replace(SEASON,end=START+timedelta(days=2))
        boundary=START+timedelta(days=1)
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            store.advance(season,[],boundary)
            self.assertEqual(store.archives(season.id),[])
            report=store.advance(season,[],boundary+STEP)
            saved=store.archives(season.id)
            self.assertEqual({t["kind"] for t in saved},{"day","week"})
            from custom_components.market_insights.championship_store import encode
            from dataclasses import asdict
            import json
            expected=json.loads(encode(asdict(completed_standings(season,report,"day",boundary))))
            self.assertIn(expected,saved)
            final=store.advance(season,[],season.end)
            self.assertEqual(final,replay([],START,season.end,UNIVERSE))
            archived=store.archives(season.id)
            self.assertEqual(len([t for t in archived if t["kind"]=="day"]),2)
            self.assertEqual(len([t for t in archived if t["kind"]=="season"]),1)
            self.assertEqual(store.advance(season,[],season.end),final)
            self.assertEqual(store.archives(season.id),archived)
            self.assertIsNotNone(store.evidence(season.id,season.end))
            late=Quote(UNIVERSE[0][0],"SEK",Decimal(100),season.end-timedelta(seconds=1),season.end,UNIVERSE[0][1])
            with self.assertRaisesRegex(ValueError,"Sealed"):
                store.advance(season,[late],season.end)

    def test_archive_transaction_failure_rolls_back(self):
        season=replace(SEASON,end=START+STEP*2)
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            store.advance(season,[],START+STEP)
            with patch.object(store,"_archive",side_effect=RuntimeError("archive failed")):
                with self.assertRaisesRegex(RuntimeError,"archive failed"):
                    store.advance(season,[],season.end)
            self.assertIsNone(store.evidence(season.id,season.end))
            self.assertEqual(store.next_tick(season),START+STEP)
            self.assertEqual(store.archives(season.id),[])

    def test_compact_projection_equivalence_and_restart(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            for n in (1,4,8,12,20):
                end=START+STEP*n
                report=store.advance(SEASON,rows,end,compact=True)
                self.assertEqual(report,replay(rows,START,end,UNIVERSE))
                store=IncrementalChampionshipStore(d)
                self.assertEqual(store.advance(SEASON,rows,end,compact=True),report)
            store.audit(SEASON.id)
            with sqlite3.connect(store.path) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM result_projection").fetchone()[0],20)

    def test_compact_path_does_not_decode_old_evidence(self):
        from custom_components.market_insights import championship_state as module
        rows=quotes()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            store.advance(SEASON,rows,START+STEP*4,compact=True)
            original=module.unpack
            def check(payload,digest):
                event=original(payload,digest)
                if "decisions" in event:
                    raise AssertionError("Full evidence decoded on routine compact advance")
                return event
            with patch.object(module,"unpack",side_effect=check):
                report=store.advance(SEASON,rows,START+STEP*5,compact=True)
            self.assertEqual(report,replay(rows,START,START+STEP*5,UNIVERSE))

    def test_legacy_projection_migration_and_link_validation(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            end=START+STEP*3
            expected=store.advance(SEASON,rows,end)
            with sqlite3.connect(store.path) as db:
                db.execute("DROP TABLE result_projection")
            store=IncrementalChampionshipStore(d)
            self.assertEqual(store.advance(SEASON,rows,end,compact=True),expected)
            with sqlite3.connect(store.path) as db:
                db.execute("UPDATE result_projection SET evidence_digest='bad'")
            with self.assertRaisesRegex(ValueError,"Corrupt"):
                store.advance(SEASON,rows,end,compact=True)
            with self.assertRaisesRegex(ValueError,"Corrupt"):
                IncrementalChampionshipStore(d).audit(SEASON.id)

    def test_restart_audits_full_evidence(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            end=START+STEP*2
            store.advance(SEASON,rows,end,compact=True)
            with sqlite3.connect(store.path) as db:
                db.execute("UPDATE intervals SET payload=? WHERE at=?",(b"invalid",START.isoformat(timespec="microseconds")))
            with self.assertRaises(Exception):
                IncrementalChampionshipStore(d).advance(SEASON,rows,end,compact=True)

    def test_summary_exact_stats_periods_restart_and_archives(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            for n in (1,4,8,12,20):
                end=START+STEP*n
                report=store.advance(SEASON,rows,end,compact=True,summary=True)
                ref=replay(rows,START,end,UNIVERSE)
                self.assertEqual(report.input_digest,ref.input_digest)
                for x,y in zip(report.results,ref.results):
                    for key in ("strategy","strategy_version","final","max_drawdown_pct",
                                "valuation_coverage","win_rate_pct","pending_at_end","expired"):
                        self.assertEqual(getattr(x,key),getattr(y,key))
                    self.assertEqual(x.trade_count,len(y.trades))
                    self.assertLessEqual(len(x.snapshots),5)
                for kind in ("day","week","month","season"):
                    self.assertEqual(standings(SEASON,report,kind,end),standings(SEASON,ref,kind,end))
                store=IncrementalChampionshipStore(d)
                self.assertEqual(store.advance(SEASON,rows,end,compact=True,summary=True),report)
            self.assertEqual(len(store.archives(SEASON.id)),4)

    def test_summary_period_archive_catchup(self):
        from custom_components.market_insights.championship import completed_standings
        from custom_components.market_insights.championship_store import encode
        from dataclasses import asdict
        import json
        season=replace(SEASON,end=START+timedelta(days=3))
        end=START+timedelta(days=2,minutes=15)
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            store.advance(season,[],end,compact=True,summary=True)
            ref=replay([],START,end,UNIVERSE)
            archive=store.archives(season.id)
            self.assertEqual(len(archive),3)
            for t in archive:
                expected=completed_standings(season,ref,t["kind"],datetime.fromisoformat(t["end"]))
                self.assertEqual(t,json.loads(encode(asdict(expected))))

    def test_summary_migration_and_corruption(self):
        rows=quotes()
        with TemporaryDirectory() as d:
            store=IncrementalChampionshipStore(d)
            end=START+STEP*3
            store.advance(SEASON,rows,end)
            with sqlite3.connect(store.path) as db:
                db.execute("DROP TABLE result_summary")
            store=IncrementalChampionshipStore(d)
            store.advance(SEASON,rows,end,compact=True,summary=True)
            with sqlite3.connect(store.path) as db:
                db.execute("UPDATE result_summary SET digest='bad'")
            with self.assertRaisesRegex(ValueError,"Corrupt"):
                store.advance(SEASON,rows,end,compact=True,summary=True)

    def test_receipt_cursor_reference_digest_and_restart(self):
        from custom_components.market_insights.storage import QuoteStore
        rows=quotes()
        with TemporaryDirectory() as d:
            ledger=QuoteStore(d)
            store=IncrementalChampionshipStore(d)
            for n in (1,2,4,8,12,20):
                end=START+STEP*n
                ledger.append([q for q in rows if q.received_at<=end])
                report=store.advance_from_store(SEASON,ledger,end)
                ref=replay(ledger.championship_input(SEASON.universe,START-STEP*500,end),START,end,UNIVERSE)
                self.assertEqual(report.input_digest,ref.input_digest)
                self.assertEqual(store.last_receipt_mode,"full" if n in (1,12) else "delta")
                if n not in (1,12):
                    self.assertLess(store.last_receipt_rows,store.last_quote_count)
                for x,y in zip(report.results,ref.results):
                    self.assertEqual(x.final,y.final)
                    self.assertEqual(x.trade_count,len(y.trades))
                    self.assertEqual(x.max_drawdown_pct,y.max_drawdown_pct)
                    self.assertEqual(x.valuation_coverage,y.valuation_coverage)
                for kind in ("day","week","month","season"):
                    self.assertEqual(standings(SEASON,report,kind,end),standings(SEASON,ref,kind,end))
                if n==8:
                    store=IncrementalChampionshipStore(d)
            self.assertIsNotNone(store.evidence(SEASON.id,SEASON.end))

    def test_cursor_late_insert_and_mutation_fail_closed(self):
        from custom_components.market_insights.storage import QuoteStore
        for change in ("insert","update","delete"):
            with self.subTest(change=change), TemporaryDirectory() as d:
                ledger=QuoteStore(d)
                ledger.append(quotes())
                store=IncrementalChampionshipStore(d)
                end=START+STEP*2
                store.advance_from_store(SEASON,ledger,end)
                if change=="insert":
                    ledger.append([Quote(UNIVERSE[0][0],"SEK",Decimal(123),START-timedelta(seconds=5),START,UNIVERSE[0][1])])
                else:
                    with sqlite3.connect(ledger.path) as db:
                        if change=="update":
                            db.execute("UPDATE quotes SET price='999' WHERE received<=?",(START.isoformat(timespec="microseconds"),))
                        else:
                            db.execute("DELETE FROM quotes WHERE received<=?",(START.isoformat(timespec="microseconds"),))
                with self.assertRaisesRegex(ValueError,"prefix changed"):
                    store.advance_from_store(SEASON,ledger,end+STEP)
                self.assertEqual(store.next_tick(SEASON),end)

    def test_cursor_rollback_and_uncommitted_receipt(self):
        from custom_components.market_insights.storage import QuoteStore
        with TemporaryDirectory() as d:
            ledger=QuoteStore(d)
            ledger.append(quotes())
            store=IncrementalChampionshipStore(d)
            end=START+STEP
            store.advance_from_store(SEASON,ledger,end)
            new=Quote(UNIVERSE[0][0],"SEK",Decimal(123),end,end,UNIVERSE[0][1])
            ledger.append([new])
            # This receipt was not eligible at the previous report cutoff.
            # It must be included exactly once after the next tick.
            with patch.object(store,"_archive",side_effect=RuntimeError("crash")):
                with self.assertRaisesRegex(RuntimeError,"crash"):
                    store.advance_from_store(SEASON,ledger,end+STEP)
            self.assertEqual(store.next_tick(SEASON),end)
            result=store.advance_from_store(SEASON,ledger,end+STEP)
            ref=replay(ledger.championship_input(SEASON.universe,START-STEP*500,end+STEP),START,end+STEP,UNIVERSE)
            self.assertEqual(result.input_digest,ref.input_digest)
            self.assertEqual(result,store.advance_from_store(SEASON,ledger,end+STEP))

    def test_cursor_legacy_and_full_reference_path(self):
        from custom_components.market_insights.storage import QuoteStore
        with TemporaryDirectory() as d:
            ledger=QuoteStore(d)
            ledger.append(quotes())
            store=IncrementalChampionshipStore(d)
            end=START+STEP
            full=ledger.championship_input(SEASON.universe,START-STEP*500,end)
            store.advance(SEASON,full,end)
            summary=store.advance_from_store(SEASON,ledger,end)
            self.assertEqual(store.last_receipt_mode,"full")
            self.assertEqual(summary.input_digest,replay(full,START,end,UNIVERSE).input_digest)
            store.advance_from_store(SEASON,ledger,end+STEP)
            self.assertEqual(store.last_receipt_mode,"delta")
            end+=STEP
            full=ledger.championship_input(SEASON.universe,START-STEP*500,end)
            self.assertEqual(store.advance(SEASON,full,end),replay(full,START,end,UNIVERSE))
            store.advance_from_store(SEASON,ledger,end+STEP)
            self.assertEqual(store.last_receipt_mode,"full")

    def test_cursor_replace_with_new_received_time_detected(self):
        from custom_components.market_insights.storage import QuoteStore
        with TemporaryDirectory() as d:
            ledger=QuoteStore(d)
            ledger.append(quotes())
            store=IncrementalChampionshipStore(d)
            end=START+STEP*2
            store.advance_from_store(SEASON,ledger,end)
            with sqlite3.connect(ledger.path) as db:
                row=db.execute("SELECT instrument,currency,source,observed,received,price FROM quotes WHERE received<=? LIMIT 1",(START.isoformat(timespec="microseconds"),)).fetchone()
                db.execute("INSERT OR REPLACE INTO quotes VALUES(?,?,?,?,?,?)",(*row[:4],end.isoformat(timespec="microseconds"),"999"))
            with self.assertRaisesRegex(ValueError,"prefix changed"):
                store.advance_from_store(SEASON,ledger,end+STEP)

    def test_duplicate_insert_does_not_invalidate_cursor(self):
        from custom_components.market_insights.storage import QuoteStore
        with TemporaryDirectory() as d:
            ledger=QuoteStore(d)
            rows=quotes()
            ledger.append(rows)
            store=IncrementalChampionshipStore(d)
            store.advance_from_store(SEASON,ledger,START+STEP)
            self.assertEqual(ledger.append(rows),0)
            count,outcomes=ledger.append_with_outcomes(rows)
            self.assertEqual(count,0)
            self.assertTrue(all(r["write"]=="duplicate" for r in outcomes))
            store.advance_from_store(SEASON,ledger,START+STEP*2)
            self.assertEqual(store.last_receipt_mode,"delta")
