"""Authenticated search and admin-only watchlist updates."""
import asyncio
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN
from .watchlist import normalize, valid_id, MAX_WATCH
from .providers.client import ProviderError

class WatchlistView(HomeAssistantView):
    url="/api/market_insights/watchlist"
    name="api:market_insights:watchlist"
    requires_auth=True

    def entry(self,request):
        hass=request.app["hass"]
        entries=[e for e in hass.config_entries.async_entries(DOMAIN) if e.state.value=="loaded" and getattr(e,"runtime_data",None)]
        return hass,entries[0] if len(entries)==1 else None

    async def get(self,request):
        hass,entry=self.entry(request)
        if entry is None:
            return self.json({"error":"Integration not loaded"},status_code=503)
        c=entry.runtime_data
        query=request.query.get("query")
        if query is None:
            return self.json({"watchlist":list(c.watchlist.values()),"core":c.coins,"limit":MAX_WATCH})
        if not 2<=len(query.strip())<=100:
            return self.json({"error":"Invalid search"},status_code=400)
        try:
            return self.json({"results":await c.client.search(query.strip())})
        except ProviderError:
            return self.json({"error":"Search provider unavailable"},status_code=503)

    async def post(self,request):
        if not request["hass_user"].is_admin:
            return self.json({"error":"Administrator required"},status_code=403)
        hass,entry=self.entry(request)
        if entry is None:
            return self.json({"error":"Integration not loaded"},status_code=503)
        lock=hass.data.setdefault("market_insights_watchlist_lock",asyncio.Lock())
        if lock.locked():
            return self.json({"error":"Watchlist update in progress"},status_code=409)
        async with lock:
            try:
                body=await request.json()
                coin=body["id"]
                if not valid_id(coin):
                    raise ValueError("Invalid ID")
                c=entry.runtime_data
                current=normalize(entry.options.get("watchlist",[]),c.coins)
                if body["action"]=="add":
                    if coin in c.coins or coin in current or len(current)>=MAX_WATCH:
                        raise ValueError("Already watched or limit reached")
                    row=await c.client.coin_metadata(coin)
                    if row is None:
                        raise ValueError("Instrument not found")
                    quotes=await c.client.fetch([coin],include_usd=True)
                    if not any(q.instrument_id=="crypto:"+coin and q.currency=="SEK" for q in quotes):
                        raise ValueError("No valid SEK quote")
                    current[coin]=row
                elif body["action"]=="remove":
                    if coin not in current:
                        raise ValueError("Not a watch-only instrument")
                    del current[coin]
                else:
                    raise ValueError("Invalid action")
                rows=list(current.values())
                normalize(rows,c.coins)
                hass.config_entries.async_update_entry(entry,options={**entry.options,"watchlist":rows})
                return self.json({"watchlist":rows,"reload_required":True})
            except ValueError as exc:
                return self.json({"error":str(exc) if str(exc) in {"Invalid ID","Already watched or limit reached","Instrument not found","No valid SEK quote","Not a watch-only instrument","Invalid action","Invalid or duplicate instrument","Invalid watchlist size"} else "Invalid watchlist operation"},status_code=400)
            except (TypeError,KeyError):
                return self.json({"error":"Invalid watchlist request"},status_code=400)
            except ProviderError:
                return self.json({"error":"Provider unavailable or rate limited"},status_code=503)
