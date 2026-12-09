import unittest
from datetime import datetime,timedelta,timezone
from custom_components.market_insights.market_registry import INTERNATIONAL_LISTINGS,enabled_international,registry_snapshot
from custom_components.market_insights.providers.international_equity import normalize,daily_history,build_record
from custom_components.market_insights.analysis.daily_equity import assess_daily

NOW=datetime(2026,12,8,16,tzinfo=timezone.utc)

class InternationalTests(unittest.TestCase):
    def test_opt_in_and_budget(self):
        self.assertEqual(enabled_international({}),[])
        opts={"international_enabled":True,"international_symbols":["VOLV-B.ST","7203.T","SAP.DE","7203.T"]}
        self.assertEqual(len(enabled_international(opts)),3)
        rows=[r for r in registry_snapshot(opts)["instruments"] if r["enabled"] and r["asset_class"]=="equity"]
        self.assertEqual({r["currency"] for r in rows},{"SEK","JPY","EUR"})
        with self.assertRaises(ValueError):
            enabled_international({"international_enabled":True,"international_symbols":["SAP"]})
    def test_exact_identity(self):
        l=INTERNATIONAL_LISTINGS["SAP.DE"]
        attrs={"symbol":"SAP.DE","currency":"EUR","previous_close":200,"market_state":"REGULAR"}
        q=normalize(l,"202",attrs,"sensor.sap",NOW,NOW)
        self.assertEqual(q["currency"],"EUR")
        self.assertEqual(q["identity_status"],"unverified_exchange_and_type")
        for bad in ({"symbol":"SAP"},{"currency":"USD"}):
            with self.assertRaises(ValueError):
                normalize(l,"202",{**attrs,**bad},"sensor.sap",NOW,NOW)
        self.assertFalse(normalize(l,"202",attrs,"sensor.sap",NOW-timedelta(hours=2),NOW)["session_fresh"])
    def test_daily_local_date_and_native_currency(self):
        l=INTERNATIONAL_LISTINGS["7203.T"]
        now=datetime(2026,12,8,16,tzinfo=timezone.utc)
        rows=[["2026-12-07",2000],["2026-12-08",2100],["2026-12-09",2200]]
        h=daily_history(l,"7203.T","JPY",rows,now)
        self.assertEqual(h["current_exchange_date_excluded"],"2026-12-09")
        self.assertEqual(len(h["points"]),2)
        d=assess_daily(h,now,listing=l)
        self.assertEqual(d["currency"],"JPY")
        self.assertEqual(d["last_date"],"2026-12-08")
        with self.assertRaises(ValueError):
            assess_daily(h,now)
        with self.assertRaises(ValueError):
            daily_history(l,"7203.T","USD",rows,now)
    def test_separate_daily_and_quote(self):
        l=INTERNATIONAL_LISTINGS["VOLV-B.ST"]
        attrs={"symbol":"VOLV-B.ST","currency":"SEK","previous_close":100}
        state=("105",attrs,"sensor.volvo",NOW)
        r=build_record(l,[state],[],NOW)
        self.assertEqual(r["status"],"ok")
        self.assertEqual(r["daily_analysis"]["status"],"source_unavailable")
        cache=("VOLV-B.ST","SEK",[["2026-12-07",100]])
        r=build_record(l,[],[cache],NOW)
        self.assertIsNone(r["quote"])
        self.assertEqual(r["daily_analysis"]["status"],"warming_up")
        r=build_record(l,[state,state],[cache],NOW)
        self.assertEqual(r["status"],"ambiguous_source")
        self.assertIsNone(r["history"])
