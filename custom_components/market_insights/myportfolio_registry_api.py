"""Local admin-only metadata registry; never reads accounts, positions or journal."""
import asyncio
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers.storage import Store
from .myportfolio_registry import SCHEMA, apply_change, validate_snapshot
from .const import DOMAIN

KEY='market_insights_myportfolio_registry_v1'
CAPABILITIES={'identity':'user_supplied_unverified','quote_collection':False,'candidate_search':True,'source_binding':True,'candidate_scope':'local_easy_stock_equity_exact_symbol','analysis':False}

def resources(hass):
    # Created and accessed in the HA event loop; no shared provider clients.
    if KEY not in hass.data:
        hass.data[KEY]={'store':Store(hass,1,'market_insights.myportfolio_registry'),'lock':asyncio.Lock()}
    return hass.data[KEY]

class MyPortfolioRegistryView(HomeAssistantView):
    url='/api/market_insights/myportfolio_registry'
    name='api:market_insights:myportfolio_registry'
    requires_auth=True

    def response(self,data,status=200):
        return web.json_response(data,status=status,headers={'Cache-Control':'no-store'})

    def loaded(self,hass):
        entries=[e for e in hass.config_entries.async_entries(DOMAIN)
                 if e.state.value=='loaded' and getattr(e,'runtime_data',None)]
        return len(entries)==1

    async def get(self,request):
        if request.get('hass_user') is None or not request['hass_user'].is_admin:
            return self.response({'error':'Administrator required'},403)
        if not self.loaded(request.app['hass']):
            return self.response({'error':'Integration not loaded'},503)
        state=resources(request.app['hass'])
        async with state['lock']:
            try:
                saved=await state['store'].async_load()
                return self.response({**validate_snapshot(saved if saved is not None else {'schema':SCHEMA,'revision':0,'instruments':[]}), 'capabilities':CAPABILITIES})
            except (ValueError,TypeError,KeyError,OSError):
                return self.response({'error':'Registry unavailable'},503)

    async def post(self,request):
        if request.get('hass_user') is None or not request['hass_user'].is_admin:
            return self.response({'error':'Administrator required'},403)
        if request.content_type!='application/json' or request.content_length is None or request.content_length>16384:
            return self.response({'error':'Invalid request'},400)
        if not self.loaded(request.app['hass']):
            return self.response({'error':'Integration not loaded'},503)
        state=resources(request.app['hass'])
        async with state['lock']:
            try:
                saved=await state['store'].async_load()
                current=validate_snapshot(saved if saved is not None else {'schema':SCHEMA,'revision':0,'instruments':[]})
            except (ValueError,TypeError,KeyError,OSError):
                return self.response({'error':'Registry unavailable'},503)
            try:
                body=await request.json()
                result,changed=apply_change(current,body)
            except RuntimeError:
                return self.response({'error':'Registry changed; reload and review'},409)
            except (ValueError,TypeError,KeyError):
                return self.response({'error':'Invalid metadata or review'},400)
            if changed:
                try:
                    await state['store'].async_save(result)
                except OSError:
                    return self.response({'error':'Registry unavailable'},503)
            return self.response({'changed':changed,**result,'capabilities':CAPABILITIES})
