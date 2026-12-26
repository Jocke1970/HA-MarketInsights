"""Admin-only candidate search using existing enabled Easy Stock sensors."""
from datetime import datetime, timezone
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers import entity_registry as er
from .myportfolio_registry import validate
from .myportfolio_candidates import candidates
from .myportfolio_registry_api import MyPortfolioRegistryView

class MyPortfolioCandidatesView(HomeAssistantView):
    url='/api/market_insights/myportfolio_candidates'
    name='api:market_insights:myportfolio_candidates'
    requires_auth=True

    def response(self,data,status=200):
        return web.json_response(data,status=status,headers={'Cache-Control':'no-store'})

    async def post(self,request):
        if request.get('hass_user') is None or not request['hass_user'].is_admin:
            return self.response({'error':'Administrator required'},403)
        if not MyPortfolioRegistryView().loaded(request.app['hass']):
            return self.response({'error':'Integration not loaded'},503)
        if request.content_type!='application/json' or request.content_length is None or request.content_length>16384:
            return self.response({'error':'Invalid request'},400)
        try:
            body=await request.json()
            if not isinstance(body,dict) or set(body)!={'instrument'}:
                raise ValueError('Invalid request')
            instrument=validate(body['instrument'])
            if instrument['kind']!='equity':
                raise ValueError('Only equity candidates are supported')
        except (ValueError,TypeError,KeyError):
            return self.response({'error':'Invalid instrument metadata'},400)
        hass=request.app['hass'];rows=[]
        for item in er.async_get(hass).entities.values():
            if item.platform!='easy_stock' or item.domain!='sensor' or item.disabled_by is not None:
                continue
            state=hass.states.get(item.entity_id)
            if state is not None:
                rows.append({'entity_id':item.entity_id,'state':state.state,'attributes':state.attributes,'last_updated':state.last_updated})
        return self.response(candidates(instrument,rows,datetime.now(timezone.utc)))
