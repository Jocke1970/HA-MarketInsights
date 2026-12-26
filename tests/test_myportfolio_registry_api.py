import asyncio
import importlib
import json
from types import ModuleType,SimpleNamespace
import sys
import unittest
from unittest.mock import patch

aiohttp=ModuleType('aiohttp');web=ModuleType('aiohttp.web')
class FakeResponse:
    def __init__(self,data,status,headers):self.text=json.dumps(data);self.status=status;self.headers=headers
def json_response(data,status=200,headers=None):return FakeResponse(data,status,headers or {})
web.json_response=json_response;aiohttp.web=web
ha=ModuleType('homeassistant');components=ModuleType('homeassistant.components');http=ModuleType('homeassistant.components.http');http.HomeAssistantView=type('HomeAssistantView',(),{})
helpers=ModuleType('homeassistant.helpers');storage=ModuleType('homeassistant.helpers.storage');registry=ModuleType('homeassistant.helpers.entity_registry')
helpers.entity_registry=registry
class FakeStore:
    db={}
    def __init__(self,hass,version,key):self.key=key
    async def async_load(self):return self.db.get(self.key)
    async def async_save(self,value):self.db[self.key]=value
storage.Store=FakeStore
const=ModuleType('custom_components.market_insights.const');const.DOMAIN='market_insights'
with patch.dict(sys.modules,{'aiohttp':aiohttp,'aiohttp.web':web,'homeassistant':ha,'homeassistant.components':components,'homeassistant.components.http':http,'homeassistant.helpers':helpers,'homeassistant.helpers.storage':storage,'homeassistant.helpers.entity_registry':registry,'custom_components.market_insights.const':const}):
    api=importlib.import_module('custom_components.market_insights.myportfolio_registry_api')
    candidate_api=importlib.import_module('custom_components.market_insights.myportfolio_candidates_api')
    source_api=importlib.import_module('custom_components.market_insights.myportfolio_sources_api')

class Request(dict):
    content_type='application/json';content_length=100
    def __init__(self,hass,admin=True,body=None):
        super().__init__(hass_user=SimpleNamespace(is_admin=admin));self.app={'hass':hass};self.body=body
    async def json(self):return self.body

class ApiTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        FakeStore.db.clear()
        entry=SimpleNamespace(state=SimpleNamespace(value='loaded'),runtime_data=object())
        self.hass=SimpleNamespace(data={},config_entries=SimpleNamespace(async_entries=lambda _: [entry]))
        self.item={'instrument_id':'crypto:bitcoin','kind':'crypto','symbol':'BTC','name':'Bitcoin','currency':'USD','exchange_mic':None,'isin':None,'provider_symbol':'bitcoin','source':'coingecko','active':True}
        self.view=api.MyPortfolioRegistryView()
    async def test_admin_isolation_revision_and_persistence(self):
        self.assertEqual((await self.view.get(Request(self.hass,admin=False))).status,403)
        self.assertEqual((await self.view.post(Request(self.hass,admin=False))).status,403)
        req={'expected_revision':0,'reviewed':True,'instrument':self.item}
        a,b=await asyncio.gather(self.view.post(Request(self.hass,body=req)),self.view.post(Request(self.hass,body=req)))
        self.assertEqual(sorted([a.status,b.status]),[200,409])
        self.hass.data={}
        response=await self.view.get(Request(self.hass))
        self.assertEqual(response.headers['Cache-Control'],'no-store')
        result=json.loads(response.text)
        self.assertEqual(result['revision'],1);self.assertEqual(result['instruments'],[self.item]);self.assertEqual(result['capabilities']['identity'],'user_supplied_unverified');self.assertFalse(result['capabilities']['quote_collection'])
        bad={**req,'expected_revision':1,'instrument':{**self.item,'quantity':12}}
        self.assertEqual((await self.view.post(Request(self.hass,body=bad))).status,400)
        self.assertEqual(json.loads((await self.view.get(Request(self.hass))).text),result)
    async def test_corrupt_storage_is_not_overwritten(self):
        FakeStore.db[api.KEY.replace('_myportfolio_registry_v1','.myportfolio_registry')]={'schema':9}
        response=await self.view.post(Request(self.hass,body={}))
        self.assertEqual(response.status,503)
        self.assertEqual(FakeStore.db['market_insights.myportfolio_registry'],{'schema':9})

    async def test_candidates_admin_only_no_mutation_and_enabled_easy_stock_only(self):
        from datetime import datetime, timezone
        rows=[SimpleNamespace(platform='easy_stock',domain='sensor',disabled_by=None,entity_id='sensor.good'),
              SimpleNamespace(platform='easy_stock',domain='sensor',disabled_by='user',entity_id='sensor.disabled'),
              SimpleNamespace(platform='other',domain='sensor',disabled_by=None,entity_id='sensor.other')]
        registry.async_get=lambda hass:SimpleNamespace(entities={r.entity_id:r for r in rows})
        self.hass.states=SimpleNamespace(get=lambda entity:SimpleNamespace(state='10',attributes={'symbol':'DEMO','currency':'USD','unit_of_measurement':'USD'},last_updated=datetime.now(timezone.utc)))
        item={'instrument_id':'equity:XNAS:DEMO','kind':'equity','symbol':'DEMO','name':'Example','currency':'USD','exchange_mic':'XNGS','isin':None,'provider_symbol':'DEMO','source':'easy_stock','active':True}
        view=candidate_api.MyPortfolioCandidatesView()
        self.assertEqual((await view.post(Request(self.hass,admin=False,body={'instrument':item}))).status,403)
        response=await view.post(Request(self.hass,body={'instrument':item}))
        self.assertEqual(response.status,200);result=json.loads(response.text)
        self.assertEqual([x['entity_id'] for x in result['candidates']],['sensor.good'])
        self.assertFalse(result['auto_selection']);self.assertTrue(result['candidates'][0]['user_confirmation_required'])
        self.assertEqual(FakeStore.db,{})
        bad={**item,'quantity':1}
        self.assertEqual((await view.post(Request(self.hass,body={'instrument':bad}))).status,400)

    async def test_source_binding_is_admin_only_persistent_and_invalidated_on_metadata_change(self):
        from datetime import datetime,timezone
        item={'instrument_id':'equity:XNAS:DEMO','kind':'equity','symbol':'DEMO','name':'Example','currency':'USD','exchange_mic':'XNGS','isin':None,'provider_symbol':'DEMO','source':'easy_stock','active':True}
        FakeStore.db['market_insights.myportfolio_registry']={'schema':1,'revision':1,'instruments':[item]}
        ent=SimpleNamespace(platform='easy_stock',domain='sensor',disabled_by=None,entity_id='sensor.demo',unique_id='easy_stock_DEMO')
        registry.async_get=lambda hass:SimpleNamespace(entities={ent.entity_id:ent})
        state=SimpleNamespace(state='12.3',attributes={'symbol':'DEMO','currency':'USD','unit_of_measurement':'USD'},last_updated=datetime.now(timezone.utc))
        self.hass.states=SimpleNamespace(get=lambda entity:state if entity==ent.entity_id else None)
        source_api.er=registry
        self.hass.data['easy_stock']={'demo':SimpleNamespace(symbol='DEMO',data={'currency':'USD'},_history=[['2020-01-02',10]],last_update_success=True)}
        view=source_api.MyPortfolioSourcesView()
        req={'instrument_id':item['instrument_id'],'entity_id':ent.entity_id,'expected_registry_revision':1,'expected_binding_revision':0,'reviewed':True}
        self.assertEqual((await view.post(Request(self.hass,admin=False,body=req))).status,403)
        self.assertEqual((await view.post(Request(self.hass,body={**req,'reviewed':False}))).status,400)
        self.assertEqual((await view.post(Request(self.hass,body=req))).status,200)
        self.assertEqual((await view.post(Request(self.hass,body=req))).status,409)
        query=Request(self.hass);query.query={'instrument_id':item['instrument_id']}
        result=json.loads((await view.get(query)).text)
        self.assertEqual(result['status'],'available');self.assertEqual(result['price'],'12.3')
        self.assertEqual(result['identity_status'],'user_confirmed_unverified');self.assertEqual(result['history']['status'],'available')
        local,status=await source_api.async_source_snapshot(self.hass,item['instrument_id'])
        self.assertEqual(status,200);self.assertEqual(local['price'],result['price'])
        self.assertEqual(local['history']['status'],'not_requested')
        self.assertEqual(await source_api.async_reviewed_equity_sources(self.hass),[{'instrument_id':item['instrument_id'],'symbol':'DEMO'}])
        from datetime import timedelta
        state.last_updated=datetime.now(timezone.utc)-timedelta(hours=2)
        stale=json.loads((await view.get(query)).text)
        self.assertEqual(stale['status'],'source_unavailable_or_stale');self.assertIsNone(stale['price']);self.assertEqual(stale['history']['status'],'available')
        state.last_updated=datetime.now(timezone.utc)
        state.attributes['currency']='SEK'
        self.assertEqual(json.loads((await view.get(query)).text)['status'],'source_identity_conflict')
        state.attributes['currency']='USD' 
        ent.entity_id='sensor.renamed'
        self.hass.data={}
        result=json.loads((await view.get(query)).text)
        self.assertEqual(result['status'],'available');self.assertEqual(result['source_entity'],'sensor.renamed')
        FakeStore.db['market_insights.myportfolio_registry']['instruments'][0]['currency']='SEK'
        result=json.loads((await view.get(query)).text)
        self.assertEqual(result['status'],'metadata_changed_review_required');self.assertIsNone(result['price'])
