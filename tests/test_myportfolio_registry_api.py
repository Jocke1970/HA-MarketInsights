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
helpers=ModuleType('homeassistant.helpers');storage=ModuleType('homeassistant.helpers.storage')
class FakeStore:
    db={}
    def __init__(self,hass,version,key):self.key=key
    async def async_load(self):return self.db.get(self.key)
    async def async_save(self,value):self.db[self.key]=value
storage.Store=FakeStore
const=ModuleType('custom_components.market_insights.const');const.DOMAIN='market_insights'
with patch.dict(sys.modules,{'aiohttp':aiohttp,'aiohttp.web':web,'homeassistant':ha,'homeassistant.components':components,'homeassistant.components.http':http,'homeassistant.helpers':helpers,'homeassistant.helpers.storage':storage,'custom_components.market_insights.const':const}):
    api=importlib.import_module('custom_components.market_insights.myportfolio_registry_api')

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
