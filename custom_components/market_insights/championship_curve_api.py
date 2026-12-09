"""Authenticated, current-preseason-only historical valuation endpoint."""
from dataclasses import replace
from datetime import datetime
import sqlite3
import zlib
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN
from .championship import seasons
from .championship_curves import read_curve

class ChampionshipCurveView(HomeAssistantView):
    url="/api/market_insights/championship_curve"
    name="api:market_insights:championship_curve"
    requires_auth=True

    async def get(self,request):
        kind=request.query.get("period","season")
        if kind not in ("day","week","month","season"):
            return self.json({"error":"Invalid period"},status_code=400)
        hass=request.app["hass"]
        entries=[e for e in hass.config_entries.async_entries(DOMAIN)
                 if e.state.value=="loaded" and getattr(e,"runtime_data",None)]
        if len(entries)!=1:
            return self.json({"error":"Integration not loaded"},status_code=503)
        c=entries[0].runtime_data
        report=c.preseason
        if (c.championship_state is None or report.get("mode")!="persistent_preseason"
                or report.get("status") not in ("active","ended","catching_up")
                or report.get("official_enabled") is not False):
            return self.json({"error":"Committed preseason history unavailable"},status_code=503)
        try:
            season,_=seasons(tuple((f"crypto:{coin}","coingecko") for coin in c.coins))
            season=replace(season,id=season.id+"_"+season.fingerprint)
            if report.get("run_id")!=season.id:
                raise ValueError("Run changed")
            as_of=datetime.fromisoformat(report["as_of"])
            result=await hass.async_add_executor_job(read_curve,c.championship_state.path,season,kind,as_of)
            return self.json(result)
        except (ValueError,TypeError,KeyError,ArithmeticError,OSError,sqlite3.Error,zlib.error):
            return self.json({"error":"Committed valuation storage unavailable or inconsistent"},status_code=503)
