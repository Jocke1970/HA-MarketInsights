"""Reviewed metadata-only binding; read already existing Easy Stock data."""
from datetime import datetime, timezone
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from .myportfolio_candidates import candidates
from .myportfolio_registry import SCHEMA, validate_snapshot
from .myportfolio_registry_api import MyPortfolioRegistryView, resources
from .myportfolio_sources import fingerprint, valid_source, valid_identity, price_text, daily_history

KEY='market_insights_myportfolio_bindings_v1'

def binding_store(hass):
    if KEY not in hass.data:hass.data[KEY]=Store(hass,1,'market_insights.myportfolio_bindings')
    return hass.data[KEY]

def snapshot(value):
    if value is None:return {'schema':1,'revision':0,'bindings':[]}
    if not isinstance(value,dict) or set(value)!={'schema','revision','bindings'} or type(value['schema']) is not int or value['schema']!=1 or type(value['revision']) is not int or value['revision']<0 or not isinstance(value['bindings'],list) or len(value['bindings'])>200:raise ValueError()
    rows=value['bindings'];ids=set();uids=set()
    for r in rows:
        if not isinstance(r,dict) or set(r)!={'instrument_id','unique_id','fingerprint'} or not all(isinstance(r[k],str) and 0<len(r[k])<=128 for k in r):raise ValueError()
        if len(r['fingerprint'])!=64 or any(c not in '0123456789abcdef' for c in r['fingerprint']) or r['instrument_id'] in ids or r['unique_id'] in uids:raise ValueError()
        ids.add(r['instrument_id']);uids.add(r['unique_id'])
    return value

def inventory(hass):
    result=[]
    for item in er.async_get(hass).entities.values():
        if item.platform!='easy_stock' or item.domain!='sensor' or item.disabled_by is not None or not isinstance(item.unique_id,str) or not 0<len(item.unique_id)<=128:continue
        state=hass.states.get(item.entity_id)
        if state is not None:
            result.append((item,{'entity_id':item.entity_id,'state':state.state,'attributes':state.attributes,'last_updated':state.last_updated}))
    return result

def assess(instrument,entries,now,uid=None):
    selected=[(item,row) for item,row in entries if uid is None or item.unique_id==uid]
    if uid is not None and len(selected)!=1:return None,None
    rows=[row for _,row in selected]
    result=candidates(instrument,rows,now)
    if len(result['candidates'])!=1:return None,None
    candidate=result['candidates'][0]
    entry=next(((item,row) for item,row in selected if row['entity_id']==candidate['entity_id']),None)
    return candidate,entry

async def async_source_snapshot(hass, instrument_id, *, include_history=False):
    """Trusted local integration API. Input contains instrument identity only."""
    def reply(data, status=200):
        return data, status
    if not MyPortfolioRegistryView().loaded(hass):return reply({'error':'Integration not loaded'},503)
    if not isinstance(instrument_id,str) or len(instrument_id)>128:return reply({'error':'Invalid instrument'},400)
    async with resources(hass)['lock']:
        try:reg,bindings=await MyPortfolioSourcesView().stores(hass)
        except (ValueError,TypeError,KeyError,OSError):return reply({'error':'Registry unavailable'},503)
        instrument=next((x for x in reg['instruments'] if x['instrument_id']==instrument_id),None)
        binding=next((x for x in bindings['bindings'] if x['instrument_id']==instrument_id),None)
        base={'schema':1,'registry_revision':reg['revision'],'binding_revision':bindings['revision'],'instrument_id':instrument_id,'price':None,'history':{'status':'unavailable','points':[]}}
        if instrument is None:return reply({**base,'status':'instrument_missing'},404)
        if not instrument['active']:return reply({**base,'status':'inactive'})
        if binding is None:return reply({**base,'status':'unbound'})
        if binding['fingerprint']!=fingerprint(instrument):return reply({**base,'status':'metadata_changed_review_required'})
        now=datetime.now(timezone.utc);entries=inventory(hass)
        candidate,entry=assess(instrument,entries,now,binding['unique_id'])
        if not candidate or not entry:return reply({**base,'status':'source_missing_or_ambiguous'})
        if not valid_identity(instrument,candidate):return reply({**base,'status':'source_identity_conflict','candidate':candidate})
        data=hass.data.get('easy_stock',{});coordinators=list(data.values()) if isinstance(data,dict) else []
        history=daily_history(instrument,coordinators,now) if include_history else {'status':'not_requested','points':[]}
        if not valid_source(instrument,candidate):
            return reply({**base,'status':'source_unavailable_or_stale','candidate':candidate,'history':history})
        value=price_text(entry[1]['state'])
        if value is None:return reply({**base,'status':'source_unavailable_or_conflict','candidate':candidate,'history':history})
        return reply({**base,'status':'available','price':value,'currency':instrument['currency'],
            'source':'easy_stock','source_entity':entry[0].entity_id,'timestamp_kind':'ha_state_update_not_trade_time',
            'source_updated_at':candidate['state_updated_at'],'identity_status':'user_confirmed_unverified',
            'history':history})


async def async_reviewed_equity_sources(hass):
    """List available reviewed USD equity bindings, without portfolio data."""
    if not MyPortfolioRegistryView().loaded(hass):
        return []
    async with resources(hass)['lock']:
        try:
            reg, _ = await MyPortfolioSourcesView().stores(hass)
        except (ValueError,TypeError,KeyError,OSError):
            return []
        items = [dict(x) for x in reg['instruments'] if x['active']
                 and x['kind']=='equity' and x['currency']=='USD']
    result=[]
    for item in items:
        data,status=await async_source_snapshot(hass,item['instrument_id'])
        if status==200 and data.get('status')=='available' and data.get('identity_status')=='user_confirmed_unverified':
            result.append({'instrument_id':item['instrument_id'],'symbol':item['symbol']})
    return result


class MyPortfolioSourcesView(HomeAssistantView):
    url='/api/market_insights/myportfolio_sources'
    name='api:market_insights:myportfolio_sources'
    requires_auth=True
    def response(self,data,status=200):return web.json_response(data,status=status,headers={'Cache-Control':'no-store'})
    def authorized(self,request):return request.get('hass_user') is not None and request['hass_user'].is_admin
    async def stores(self,hass):
        reg=await resources(hass)['store'].async_load()
        return validate_snapshot(reg if reg is not None else {'schema':SCHEMA,'revision':0,'instruments':[]}),snapshot(await binding_store(hass).async_load())
    async def get(self,request):
        if not self.authorized(request):return self.response({'error':'Administrator required'},403)
        data,status=await async_source_snapshot(request.app['hass'],request.query.get('instrument_id'),include_history=True)
        return self.response(data,status)
    async def post(self,request):
        if not self.authorized(request):return self.response({'error':'Administrator required'},403)
        hass=request.app['hass']
        if not MyPortfolioRegistryView().loaded(hass):return self.response({'error':'Integration not loaded'},503)
        if request.content_type!='application/json' or request.content_length is None or request.content_length>16384:return self.response({'error':'Invalid request'},400)
        try:
            body=await request.json()
            if not isinstance(body,dict) or set(body)!={'instrument_id','entity_id','expected_registry_revision','expected_binding_revision','reviewed'} or body['reviewed'] is not True or not isinstance(body['instrument_id'],str) or not isinstance(body['entity_id'],str) or type(body['expected_registry_revision']) is not int or type(body['expected_binding_revision']) is not int:raise ValueError()
        except (ValueError,TypeError,KeyError):return self.response({'error':'Invalid review'},400)
        async with resources(hass)['lock']:
            try:reg,bindings=await self.stores(hass)
            except (ValueError,TypeError,KeyError,OSError):return self.response({'error':'Registry unavailable'},503)
            if body['expected_registry_revision']!=reg['revision'] or body['expected_binding_revision']!=bindings['revision']:return self.response({'error':'Registry changed; reload and review'},409)
            instrument=next((r for r in reg['instruments'] if r['instrument_id']==body['instrument_id']),None)
            if instrument is None:return self.response({'error':'Instrument missing'},400)
            entries=[x for x in inventory(hass) if x[0].entity_id==body['entity_id']]
            now=datetime.now(timezone.utc);candidate,entry=assess(instrument,entries,now)
            if not candidate or not entry or not valid_source(instrument,candidate):return self.response({'error':'Source missing, stale or conflicting'},400)
            uid=entry[0].unique_id
            if any(x['unique_id']==uid and x['instrument_id']!=instrument['instrument_id'] for x in bindings['bindings']):return self.response({'error':'Source already bound to another instrument'},409)
            row={'instrument_id':instrument['instrument_id'],'unique_id':uid,'fingerprint':fingerprint(instrument)}
            old=next((x for x in bindings['bindings'] if x['instrument_id']==row['instrument_id']),None)
            if old==row:return self.response({'changed':False,'binding_revision':bindings['revision'],'candidate':candidate})
            rows=[x for x in bindings['bindings'] if x['instrument_id']!=row['instrument_id']]+[row]
            try:
                updated=snapshot({'schema':1,'revision':bindings['revision']+1,'bindings':sorted(rows,key=lambda x:x['instrument_id'])})
                await binding_store(hass).async_save(updated)
            except (ValueError,OSError):return self.response({'error':'Binding unavailable'},503)
            return self.response({'changed':True,'binding_revision':updated['revision'],'candidate':candidate})
