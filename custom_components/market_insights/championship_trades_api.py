"""Authenticated read-only committed preseason trades."""
from dataclasses import replace
from datetime import datetime
import sqlite3
import zlib
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN
from .championship import seasons
from .championship_trades import read_trades

class ChampionshipTradesView(HomeAssistantView):
    url="/api/market_insights/championship_trades"
    name="api:market_insights:championship_trades"
    requires_auth=True

    async def get(self,request):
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
            kind=request.query.get("period","season")
            strategy=request.query.get("strategy","buy_hold")
            as_of=datetime.fromisoformat(report["as_of"])
            requested=request.query.get("as_of")
            if requested is not None and datetime.fromisoformat(requested)!=as_of:
                return self.json({"error":"Report changed; restart pagination"},status_code=409)
            raw_before=request.query.get("before")
            before=datetime.fromisoformat(raw_before) if raw_before else None
            if raw_before and not requested:
                return self.json({"error":"Page cursor requires as_of"},status_code=400)
            season,_=seasons(tuple((f"crypto:{coin}","coingecko") for coin in c.coins))
            season=replace(season,id=season.id+"_"+season.fingerprint)
            if report.get("run_id")!=season.id:
                raise ValueError("Run changed")
            result=await hass.async_add_executor_job(read_trades,c.championship_state.path,season,kind,as_of,strategy,before)
            return self.json(result)
        except (ValueError,TypeError,KeyError,ArithmeticError):
            return self.json({"error":"Invalid request or committed history"},status_code=400)
        except (OSError,sqlite3.Error,zlib.error):
            return self.json({"error":"Committed trade storage unavailable or inconsistent"},status_code=503)
