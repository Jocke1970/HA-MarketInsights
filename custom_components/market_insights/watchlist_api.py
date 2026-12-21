"""Authenticated search and admin-only watchlist updates."""
import asyncio
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN, CONF_TWELVE_KEY, TWELVE_SYMBOLS
from .stock_watchlist import normalize_stocks,active_symbols,MAX_TWELVE,valid_symbol
from .watchlist import normalize, valid_id, MAX_WATCH
from .providers.client import ProviderError
from .swedish_watchlist import configured_rows,local_rows,search,updated_options,MAX_SWEDISH

class WatchlistView(HomeAssistantView):
    url="/api/market_insights/watchlist"
    name="api:market_insights:watchlist"
    requires_auth=True

    def entry(self,request):
        hass=request.app["hass"]
        entries=[e for e in hass.config_entries.async_entries(DOMAIN) if e.state.value=="loaded" and getattr(e,"runtime_data",None)]
        return hass,entries[0] if len(entries)==1 else None

    def stock_client(self,hass,entry):
        from homeassistant.helpers.aiohttp_client import async_get_clientsession
        from .providers.twelve import TwelveClient
        from .providers.budget import shared_budget
        key=entry.options.get(CONF_TWELVE_KEY,"").strip()
        if not key:
            raise ProviderError("Twelve Data not configured")
        return TwelveClient(async_get_clientsession(hass),key,shared_budget(hass))

    async def get(self,request):
        hass,entry=self.entry(request)
        if entry is None:
            return self.json({"error":"Integration not loaded"},status_code=503)
        c=entry.runtime_data
        query=request.query.get("query")
        if query is None:
            return self.json({"watchlist":list(c.watchlist.values()),"core":c.coins,"limit":MAX_WATCH,"stocks":list(normalize_stocks(entry.options.get("stock_watchlist",[])).values()),"twelve_limit":MAX_TWELVE,"twelve_count":len(active_symbols(entry.options)),**self.swedish_info(entry.options)})
        if not 2<=len(query.strip())<=100:
            return self.json({"error":"Invalid search"},status_code=400)
        try:
            if request.query.get("type")=="swedish":
                return self.json({"results":search(local_rows(hass),query.strip())})
            if request.query.get("type")=="stock":
                return self.json({"results":await self.stock_client(hass,entry).search_stocks(query.strip())})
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
                if not isinstance(body,dict):
                    raise ValueError("Invalid watchlist request")
                if body.get("type")=="swedish":
                    return self.update_swedish(hass,entry,body)
                if body.get("type")=="stock":
                    return await self.update_stock(hass,entry,body)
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
                return self.json({"watchlist":rows,"stocks":list(normalize_stocks(entry.options.get("stock_watchlist",[])).values()),"reload_required":True,**self.swedish_info(entry.options)})
            except ValueError as exc:
                return self.json({"error":str(exc) if str(exc) in {"Invalid ID","Already watched or limit reached","Instrument not found","No valid SEK quote","Not a watch-only instrument","Invalid action","Invalid or duplicate instrument","Invalid watchlist size","Enable international equities first","No matching Easy Stock source","Not a Swedish listing"} else "Invalid watchlist operation"},status_code=400)
            except (TypeError,KeyError):
                return self.json({"error":"Invalid watchlist request"},status_code=400)
            except ProviderError:
                return self.json({"error":"Provider unavailable or rate limited"},status_code=503)

    async def update_stock(self,hass,entry,body):
        symbol=body.get("id")
        if not valid_symbol(symbol):
            raise ValueError("Invalid ID")
        current=normalize_stocks(entry.options.get("stock_watchlist",[]))
        if body.get("action")=="add":
            if symbol in TWELVE_SYMBOLS or symbol in current or len(active_symbols(entry.options))>=MAX_TWELVE:
                raise ValueError("Already watched or limit reached")
            client=self.stock_client(hass,entry)
            matches=await client.search_stocks(symbol)
            row=next((x for x in matches if x["symbol"]==symbol),None)
            if row is None:
                raise ValueError("Instrument not found")
            quotes=await client.fetch([symbol],watch_stocks={symbol:row},primary=False)
            if not any(q.instrument_id=="equity:XNAS:"+symbol and q.currency=="USD" for q in quotes):
                raise ValueError("Instrument not found")
            current[symbol]=row
        elif body.get("action")=="remove":
            if symbol not in current:
                raise ValueError("Not a watch-only instrument")
            del current[symbol]
        else:
            raise ValueError("Invalid action")
        rows=list(current.values())
        normalize_stocks(rows)
        hass.config_entries.async_update_entry(entry,options={**entry.options,"stock_watchlist":rows})
        return self.json({"stocks":rows,"watchlist":list(entry.runtime_data.watchlist.values()),"reload_required":True,**self.swedish_info(entry.options)})

    def swedish_info(self,options):
        return {"swedish":configured_rows(options),"swedish_limit":MAX_SWEDISH,
                "international_enabled":options.get("international_enabled") is True}

    def update_swedish(self,hass,entry,body):
        options=updated_options(entry.options,body.get("action"),body.get("id"),
                                local_rows(hass) if body.get("action")=="add" else [])
        hass.config_entries.async_update_entry(entry,options=options)
        return self.json({"watchlist":list(entry.runtime_data.watchlist.values()),
                          "stocks":list(normalize_stocks(options.get("stock_watchlist",[])).values()),
                          **self.swedish_info(options),"reload_required":True})
