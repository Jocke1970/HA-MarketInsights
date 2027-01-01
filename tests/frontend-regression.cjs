const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
let Card;
const context={URLSearchParams,HTMLElement:class{attachShadow(){this.shadowRoot={};}},customElements:{get(){return null;},define(n,c){Card=c;}},window:{},localStorage:{getItem(){return null;},setItem(){}}};
vm.runInNewContext(fs.readFileSync("custom_components/market_insights/www/market-insights-card.js","utf8"),context);
const c=new Card();
const btc="sensor.marketinsights_btc_price",zkj="sensor.custom_zkj",fx="sensor.marketinsights_usd_sek_price",stock="sensor.marketinsights_aapl_price";
const state=(id,v,attrs)=>({entity_id:id,state:String(v),attributes:attrs,last_updated:"2026-12-06T09:00:00Z"});
c.config={entities:[btc,fx,stock]};
c._hass={states:{[btc]:state(btc,100,{coin_id:"bitcoin",symbol:"BTC",unit_of_measurement:"SEK",price_usd:10}),[zkj]:state(zkj,2,{coin_id:"polyhedra-network",symbol:"ZKJ",watch_only:true,unit_of_measurement:"SEK",price_usd:.2}),[fx]:state(fx,10,{friendly_name:"MarketInsights USD/SEK price",unit_of_measurement:"SEK"}),[stock]:state(stock,100,{friendly_name:"MarketInsights AAPL price",unit_of_measurement:"USD"}),"sensor.marketinsights_crypto_last_collection":{attributes:{active_coins:["bitcoin","polyhedra-network"]}}}};
assert.equal(c.entities().includes(zkj),true);
assert.equal(c.category(zkj),"Crypto");
assert.equal(c.displayValue(btc),100);
assert.equal(c.displayValue(stock),100);
assert.equal(c.displayUnit(stock),"USD");
c.historyCurrency="USD";
assert.equal(c.displayValue(btc),10);
assert.equal(c.displayValue(stock),100);
assert.equal(c.displayUnit(fx),"SEK");
assert.equal(c.displayValue(fx),10);
assert.equal(c.historyPoints(btc,[state(btc,100,{})]).length,0);
const rows=[state(btc,100,{price_usd:10,observed_at:"2026-12-06T08:00:00Z"}),state(btc,100,{price_usd:10,observed_at:"2026-12-06T08:00:00Z"}),state(btc,120,{price_usd:12,observed_at:"2026-12-06T08:15:00Z"})];
assert.equal(c.historyPoints(btc,rows).length,2);
assert.equal(c.historyPoints(btc,rows)[1].v,12);
c.hiddenOverview.add("polyhedra-network");
assert.equal(c.visibleEntities().includes(zkj),false);
c.tab="Crypto";
assert.equal(c.visibleEntities().includes(zkj),true);
c._hass.states.sensor_marketinsights_crypto_last_collection={};
c._hass.states["sensor.marketinsights_crypto_last_collection"].attributes.active_coins=["bitcoin"];
assert.equal(c.entities().includes(zkj),false);
assert.equal(c.detailOpen,false);
console.log("Frontend regressions passed");

const idx="sensor.marketinsights_omxs30_index";
c._hass.states[idx]=state(idx,3359.21,{instrument_id:"index:^OMX",index_name:"OMXS30",symbol:"^OMX",unit_of_measurement:"pts",source:"easy_stock",interval_minutes:15,change_percent:-.097,market_state:"CLOSED",source_entity:"sensor.omx",received_at:new Date(Date.now()-1000).toISOString(),source_state_updated_at:new Date(Date.now()-2000).toISOString()});
assert.equal(c.entities().includes(idx),true);
assert.equal(c.category(idx),"Indices");
assert.equal(c.displayUnit(idx),"pts");
assert.equal(c.displayValue(idx),3359.21);
assert.equal(c.coinId(idx),undefined);
assert.equal(c.trendValue(idx),-.097);
assert.equal(c.marketStatus(idx),"CLOSED (provider)");
assert.equal(c.providerName(idx),"Easy Stock / Yahoo Finance");
assert.equal(c.historyPoints(idx,[c._hass.states[idx]]).length,0);
assert.match(c.globalBar(),/OMXS30/);
assert.match(c.providerWorkspace(),/sensor.omx/);
c.indexPrefs["index:^OMX"]={header:false,ticker:false};
assert.equal(c.globalBar(),"");
assert.doesNotMatch(c.ticker(),/OMXS30/);
c.tab="Indices";
assert.equal(c.visibleEntities().length,1);
assert.equal(c.visibleEntities()[0],idx);

const daily=c.dailyIndexPoints([["2026-12-04",3359.21],["2026-12-03",3362.48],["2026-12-03",3362.48],["2026-02-31",1],["2026-12-02",null]],Date.parse("2026-12-01"),Date.parse("2026-12-06"));
assert.equal(daily.length,2);
assert.equal(daily[0].day,"2026-12-03");
assert.equal(daily[1].v,3359.21);

for(const values of [[3175.06,3362.48],[.0000123,.0000124],[10000,10000],[0,0]]){const scale=c.axisScale(values);assert.ok(scale.lo<=Math.min(...values));assert.ok(scale.hi>=Math.max(...values));assert.ok(scale.hi>scale.lo);assert.ok(scale.ticks.length>=2&&scale.ticks.length<=8);assert.ok(scale.ticks.every(Number.isFinite));}

assert.match(c.coinIcon(btc),/bitcoin\.png/);
assert.equal(c.coinIcon(idx),"");

const tiny=c.axisScale([1e-18,1.1e-18]);assert.ok(tiny.hi-tiny.lo<1e-17);assert.match(c.axisGrid(tiny),/e-18/);

c.sparkPoints[idx]=[{t:0,v:100},{t:900000,v:101}];assert.match(c.sparkline(idx),/#48dcb6/);assert.match(c.trend(idx),/class="trend down"/);
c.sparkPoints[idx]=[{t:0,v:101},{t:900000,v:100}];assert.match(c.sparkline(idx),/#fa778a/);
c.sparkPoints[idx]=[{t:0,v:100},{t:900000,v:100}];assert.match(c.sparkline(idx),/#91a5bd/);
c.sparkPoints[stock]=[{t:0,v:100},{t:1800000,v:101},{t:200000000,v:102},{t:201800000,v:103}];assert.equal((c.sparkline(stock).match(/<polyline/g)||[]).length,2);

// Forex is a compact independent header, not a market tile or tab.
c.tab="Overview";c.trends[fx]=-.44;c.trendSpans[fx]=86400000;
assert.match(c.fxBar(),/USD\/SEK/);assert.match(c.fxBar(),/↘/);assert.doesNotMatch(c.navigation(),/data-tab="Forex"/);assert.doesNotMatch(c.ticker(),/USD\/SEK/);assert.equal(c.visibleEntities().includes(fx),false);
c.selected=fx;c.detailOpen=true;assert.equal(c.selectionAllowed(fx),true);
c.detailOpen=false;assert.equal(c.selectionAllowed(fx),false);
c.fxPrefs[c.fxKey(fx)]=false;assert.equal(c.fxBar(),"");c.fxPrefs={};
c.config.forex_pairs=["EUR/SEK"];assert.equal(c.fxBar(),"");delete c.config.forex_pairs;
c.config.forex_header=false;assert.equal(c.fxBar(),"");delete c.config.forex_header;
const eurusd="sensor.marketinsights_eur_usd_price";c._hass.states[eurusd]=state(eurusd,1.08,{instrument_id:"fx:EUR:USD",symbol:"EUR/USD",unit_of_measurement:"USD"});c.config.entities.push(eurusd);assert.equal(c.category(eurusd),"Forex");assert.match(c.fxBar(),/EUR\/USD/);

// Hybrid supplement must not replace the primary signal model.
c._hass.states[stock].attributes.equity_mode="hybrid";c._hass.states[stock].attributes.daily_analysis={status:"ready",trend:"bullish",observations:220,required_observations:50,indicators:{ema200:95}};
assert.match(c.dailyTechnical(stock),/DAILY ANALYSIS/);assert.match(c.technical(stock),/bullish/);assert.equal(c.analysisFor(stock),undefined);assert.doesNotMatch(c.signalBadge(stock),/BUY/);
c._hass.states[stock].attributes.equity_mode="twelve_data";assert.equal(c.dailyTechnical(stock),"");

c.discoveryType="stock";c.discovery={status:"ok",candidates:[{id:"AMD",symbol:"AMD",name:"AMD",mic_code:"XNGS",price_usd:100,change_session:2,score:70,daily_analysis:{status:"ready",trend:"bullish",last_date:"2026-12-04",indicators:{rsi14:55,return_20_sessions_pct:3}}},{id:"INTC",symbol:"INTC",name:"Intel",mic_code:"XNGS",price_usd:30,change_session:0,score:50}]};assert.match(c.stockDiscoveryWorkspace(),/bullish/);assert.match(c.stockDiscoveryWorkspace(),/not configured/);assert.match(c.stockDiscoveryWorkspace(),/Session score/);

// Compact cards retain both currencies, visible chart and independent status/trend.
c.tab="Overview";c.indexPrefs={};c.trends[btc]=2.6;c.trendSpans[btc]=85680000;c.sparkPoints[btc]=[{t:0,v:10},{t:900000,v:12}];
const compactCard=c.tiles([btc],btc);assert.match(compactCard,/asset compact/);assert.match(compactCard,/asset-quote/);assert.match(compactCard,/asset-details/);assert.match(compactCard,/HOLD|NO SIGNAL/);assert.match(compactCard,/SEK/);assert.match(compactCard,/USD/);assert.ok(compactCard.indexOf('class="sparkline"')<compactCard.indexOf("asset-details"));assert.match(compactCard,/session-pill session-open/);
assert.equal(c.visibleEntities().includes(idx),false);assert.match(c.globalBar(),/OMXS30/);c.tab="Indices";assert.equal(c.visibleEntities().includes(idx),true);assert.match(c.tiles([idx],idx),/asset compact/);

// Hybrid layout keeps source models distinct, hides null rows, and retains zero.
c._hass.states[stock].attributes.equity_mode="hybrid";c._hass.states[stock].attributes.technical_analysis={status:"warming_up",observations:18,required_observations:96,currency:"USD",timeframe:"30m",missing_session_bins:0,indicators:{rsi14:65,ema20:null},signals:[]};c._hass.states[stock].attributes.daily_analysis={status:"ready",observations:251,required_observations:50,ema200_ready:true,source_entity:"sensor.aapl",trend:"mixed",indicators:{ema200:310.69,return_5_sessions_pct:-1.28,return_20_sessions_pct:2.07}};
const ta=c.technical(stock);assert.match(ta,/analysis-grid hybrid/);assert.match(ta,/aria-valuenow="18.75"/);assert.match(ta,/EMA200 ready/);assert.match(ta,/Missing buckets<\/span><span class="">0/);assert.doesNotMatch(ta,/Market Score/);assert.match(ta,/analysis-daily-/);assert.match(ta,/analysis-intraday-/);assert.match(ta,/class="down">/);assert.match(ta,/class="up">/);assert.match(ta,/sensor.aapl/);assert.match(ta,/no daily trade signal/);

// Strict range excludes Recorder's pre-window carry-in and future data.
const day=86400000,now=3*day;const sample=[{t:now-day-1,v:90},{t:now-day,v:100},{t:now-60000,v:105},{t:now+1,v:999}];assert.equal(c.withinRange(sample,now-day,now).length,2);
const sessions=[{t:0,v:100},{t:1800000,v:101},{t:day,v:102},{t:day+1800000,v:103}];assert.equal(c.marketSegments(stock,sessions).length,2);assert.equal(c.recentSession(stock,sessions).length,2);assert.equal(c.recentSession(stock,sessions)[0].v,102);assert.equal(c.recentSession(btc,sessions).length,4);assert.equal(c.recentSession(stock,sessions.slice(0,3)).length,1);assert.equal(c.marketSegments(idx,[{t:0,v:1,day:"2026-12-04"},{t:3*day,v:2,day:"2026-12-07"}]).length,1);
c.selected=stock;c.history=sessions;c.period=168;const chart=c.chart();assert.equal((chart.match(/<polyline/g)||[]).length,2);assert.equal((chart.match(/<polygon/g)||[]).length,2);

// Championship uses backend ranks, ties and period return; totals are labelled.
c.preseason=()=>({state:"active",attributes:{tables:{day:{comparable:true,standings:[{strategy:"cash_only",rank:1,return_pct:0,equity:10000,status:"ready"},{strategy:"rsi",rank:1,return_pct:0,equity:10000,status:"ready"},{strategy:"random",rank:3,return_pct:-1,equity:9500,status:"ready"}]},week:{comparable:false,standings:[{strategy:"random",rank:null,return_pct:null,equity:null,status:"missing_valuation"}]}},strategies:{random:{trades:85,max_drawdown_pct:5,fees:10,coverage:1,return_pct:-5}}}});c.champPeriod="day";let standings=c.championship();assert.match(standings,/DAY RETURN/);assert.match(standings,/TRADES<small>Season/);assert.equal((standings.match(/champ-leader">1/g)||[]).length,2);assert.match(standings,/data-champ-strategy="random"/);assert.match(standings,/champ-return/);c.champStrategy="random";assert.match(c.championship(),/Season statistics/);assert.match(c.championship(),/Total fees/);c.champPeriod="week";assert.match(c.championship(),/RANKING PAUSED/);assert.doesNotMatch(c.championship(),/champ-leader">/);

// Compact signals retain strategies, group only identical blocked reasons and fail closed on stale cached actions.
const blockedData={status:"warming_up",currency:"USD",timeframe:"30m",observations:18,required_observations:96,signals:[{strategy:"combined",action:"blocked",reason:"warming_up"},{strategy:"rsi",action:"blocked",reason:"warming_up"},{strategy:"macd",action:"blocked",reason:"warming_up"}]};
let compactSignals=c.compactSignalCard(stock,blockedData);assert.match(compactSignals,/3 blocked · warming up/);assert.equal((compactSignals.match(/class="signal-row"/g)||[]).length,3);assert.doesNotMatch(compactSignals,/class="signal-reason"/);
compactSignals=c.compactSignalCard(stock,{...blockedData,signals:[{strategy:"combined",action:"blocked",reason:"warming_up"},{strategy:"rsi",action:"blocked",reason:"stale_or_missing_quote"}]});assert.match(compactSignals,/warming up/);assert.match(compactSignals,/stale or missing quote/);assert.equal((compactSignals.match(/class="signal-reason"/g)||[]).length,2);
compactSignals=c.compactSignalCard(stock,{...blockedData,signals:[{strategy:"combined",action:"buy",reason:"old signal"},{strategy:"cash_only",action:"hold",reason:"cash_benchmark"}]});assert.doesNotMatch(compactSignals,/>BUY</);assert.match(compactSignals,/>BLOCKED</);assert.match(compactSignals,/>HOLD</);assert.match(compactSignals,/cash benchmark/);
compactSignals=c.compactSignalCard(stock,{...blockedData,status:"ready",signals:[{strategy:"combined",action:"buy",reason:"market_score_ge_65"},{strategy:"rsi",action:"sell",reason:"rsi_ge_70"}]});assert.match(compactSignals,/>BUY</);assert.match(compactSignals,/>SELL</);

// Commodity is a separate native-unit market, never a crypto/equity signal.
const gold="sensor.custom_gold";c._hass.states[gold]=state(gold,3800,{instrument_id:"commodity:GC=F",commodity_name:"Gold",symbol:"GC=F",unit_of_measurement:"USD/oz t",source:"easy_stock",market_state:"REGULAR",change_percent:1.5});assert.equal(c.entities().includes(gold),true);assert.equal(c.category(gold),"Commodities");assert.equal(c.displayUnit(gold),"USD/oz t");assert.equal(c.displayValue(gold),3800);assert.equal(c.trendValue(gold),1.5);assert.equal(c.signalBadge(gold),"");c.tab="Commodities";assert.equal(c.visibleEntities().length,1);assert.match(c.navigation(),/Commodities/);assert.match(c.tiles([gold],gold),/Gold/);c.tab="Overview";assert.equal(c.visibleEntities().includes(gold),false);

// Commodities must not appear in the index header or its settings.
assert.doesNotMatch(c.globalBar(),/Gold/);assert.doesNotMatch(c.indexSettings(),/Gold/);assert.equal(c.marketSegments(gold,[{t:0,v:100},{t:3600000,v:101}]).length,1);

c.discovery={status:"stale",scan_status:"scanning",freshness:"stale",result_day:"2026-12-07",attempted:1,candidates:[{id:"AMD",symbol:"AMD",name:"AMD",mic_code:"XNGS",price_usd:100,change_session:2,score:70}]};
const staleDiscovery=c.stockDiscoveryWorkspace();
assert.match(staleDiscovery,/result 2026-12-07/);
assert.match(staleDiscovery,/scan scanning/);
assert.match(staleDiscovery,/data-discovery-add="AMD" disabled/);

const intl="sensor.test_international_stock";c._hass.states[intl]=state(intl,2500,{instrument_id:"equity:XTKS:7203",international_equity:true,symbol:"7203",provider_symbol:"7203.T",unit_of_measurement:"JPY",source:"easy_stock",equity_mode:"international_daily",market_session_state:"closed",market_session_basis:"provider_reported",received_at:new Date(Date.now()-1000).toISOString(),source_state_updated_at:new Date(Date.now()-2000).toISOString(),change_percent:1.5,daily_analysis:{currency:"JPY",status:"ready",indicators:{}}});
assert.equal(c.entities().includes(intl),true);assert.equal(c.category(intl),"Stocks");assert.equal(c.displayUnit(intl),"JPY");assert.equal(c.displayValue(intl),2500);assert.equal(c.marketStatus(intl),"CLOSED (provider)");assert.equal(c.signalBadge(intl),"");assert.match(c.dailyTechnical(intl),/1D · JPY/);assert.equal(c.trendValue(intl),1.5);

{
const f=new Card(),now=Date.parse("2026-12-09T15:00:00Z");
f.config={entities:["sensor.us","sensor.se","sensor.jp","sensor.crypto","sensor.de"]};
const asset=(id,market,session,extra={})=>state(id,100,{instrument_id:"equity:"+market+":"+id,market_id:market,symbol:id,unit_of_measurement:"SEK",source:"easy_stock",received_at:new Date(now-60000).toISOString(),source_state_updated_at:new Date(now-60000).toISOString(),interval_minutes:15,provider_status:"ok",market_session_basis:"provider_reported",market_session_state:session,...extra});
f._hass={states:{"sensor.us":asset("sensor.us","US","open"),"sensor.se":asset("sensor.se","SE","closed"),"sensor.jp":asset("sensor.jp","JP","closed"),"sensor.de":asset("sensor.de","DE","open",{received_at:new Date(now-3600000).toISOString()}),"sensor.crypto":state("sensor.crypto",100,{coin_id:"bitcoin",symbol:"BTC",unit_of_measurement:"SEK"})}};
const groups=()=>f.marketGroups(f.visibleEntities(),now);
assert.equal(groups()[0].key,"CRYPTO");assert.equal(groups()[1].key,"US");
const get=k=>groups().find(g=>g.key===k);
assert.equal(get("DE").status,"unknown");assert.equal(f.marketExpanded(get("DE")),true);
assert.equal(f.marketExpanded(get("JP")),false);
f.marketPins.add("JP");assert.equal(f.marketExpanded(get("JP")),true);
f.marketAutoOverrides.US={status:"active",expanded:false};assert.equal(f.marketExpanded(get("US")),false);
f.marketMode="all";assert.equal(f.marketExpanded(get("US")),true);
f.marketMode="auto";delete f.marketAutoOverrides.US;f.detailOpen=true;f.selected="sensor.se";
assert.equal(f.marketExpanded(get("SE")),true);
assert.equal(f.selected,"sensor.se");
f._hass.states["sensor.us"].attributes.market_session_state="unknown";f._hass.states["sensor.us"].attributes.market_open=true;
assert.equal(f.focusEvidence("sensor.us",now),"unknown");
f._hass.states["sensor.jp"].attributes.source_state_updated_at=new Date(now-3600000).toISOString();
assert.equal(f.focusEvidence("sensor.jp",now),"unknown");
assert.match(f.marketFocus(f.visibleEntities(),f.selected),/MARKET FOCUS/);
assert.match(f.marketFocus(f.visibleEntities(),f.selected),/unknown is not closed/);
}

{
const f=new Card(),now=Date.parse("2026-12-09T15:00:00Z");
const ids=["sensor.a","sensor.b","sensor.c","sensor.d"];
f.config={entities:ids};f._hass={states:{}};
for(const [i,id] of ids.entries()){
 const profile=i===2?"sampled_30m":"daily_close";
 f._hass.states[id]=state(id,100,{instrument_id:"equity:XNAS:"+id,source:"twelve_data",market_id:"US",market_timezone:"America/New_York",unit_of_measurement:"USD",received_at:new Date(now-60000).toISOString(),interval_minutes:30,market_session_basis:"provider_reported",market_session_state:"open",stock_attention:{model_version:"stock-focus-1.0.0",status:"partial",profile,score:[70,65,100,95][i],coverage_weight_pct:70,as_of:profile==="daily_close"?"2026-12-08":"2026-12-09T14:45:00Z",direction:"down"}});
}
f._hass.states[ids[3]].attributes.received_at="2026-12-08T15:00:00Z";
assert.equal(f.stockFocusRows(ids,"US",now).join(","),ids.join(","));
f._hass.states[ids[1]].attributes.stock_attention.score=75;
assert.equal(f.stockFocusRows(ids,"US",now)[0],ids[0]);
f._hass.states[ids[1]].attributes.stock_attention.score=80;
assert.equal(f.stockFocusRows(ids,"US",now)[0],ids[1]);
assert.match(f.stockFocusBadge(ids[0],now),/Focus 70/);
assert.match(f.stockFocusBadge(ids[3],now),/Attention —/);
f.stockFocusMode="original";assert.equal(f.stockFocusRows(ids,"US",now).join(","),ids.join(","));
}

{
const f=new Card();f.champPeriod="day";
const start="2026-12-09T00:00:00.000000+00:00",end="2026-12-09T01:00:00.000000+00:00";
f.preseason=()=>({state:"active",attributes:{mode:"persistent_preseason",run_id:"run",as_of:end}});
const ids=["combined","rsi","macd","momentum","trend","buy_hold","random","cash_only"];
const points=Array.from({length:4},(_,i)=>({at:new Date(Date.parse(start)+i*900000).toISOString(),equity:ids.map((id,j)=>i===1&&j===0?null:String(10000+i+j))}));
const data={schema:1,source:"committed_valuations",official:false,currency:"SEK",interval_minutes:15,run_id:"run",period:"day",report_as_of:end,start,last_committed_at:points[3].at,sealed:false,strategy_ids:ids,point_count:4,valid_points:Object.fromEntries(ids.map((id,i)=>[id,i===0?3:4])),points};
f.curveKey=f.curveIdentity();f.curveData=f.validateChampCurve(data);
assert.match(f.champCurve(),/Committed through/);assert.match(f.champCurve(),/provisional cutoff excluded/);
assert.match(f.champCurve(),/Combined/);assert.match(f.champCurve(),/3\/4/);
assert.match(f.champCurve(),/<circle/);assert.match(f.champCurve(),/<polyline/);
f.curveHidden=new Set(ids.slice(1));assert.equal((f.champCurve().match(/<polyline/g)||[]).length,1);
assert.equal((f.champCurve().match(/<circle/g)||[]).length,1);
assert.throws(()=>f.validateChampCurve({...data,run_id:"wrong"}));
assert.throws(()=>f.validateChampCurve({...data,points:points.slice(1)}));
f.champPeriod="week";assert.doesNotMatch(f.champCurve(),/<polyline/);
}


// b20: independently colour visible trends, retain previous-close references.
c.sparkPoints[gold]=[{t:0,v:100},{t:900000,v:99}];
assert.match(c.sparkline(gold),/#fa778a/);assert.match(c.trend(gold),/class="trend up"/);
c.sparkPoints[intl]=[{t:0,v:99},{t:900000,v:100}];assert.match(c.sparkline(intl),/#48dcb6/);
{
const f=new Card();f.marketMode="all";
f._hass=c._hass;f.config=c.config;
f.marketGroups=()=>[{key:"SE",label:"Sweden",summary:"1 closed",ids:[idx],pinned:false},{key:"US",label:"USA",summary:"3 open",ids:[stock,stock,stock],pinned:false}];
const html=f.marketFocus([idx,stock],stock);
assert.match(html,/🇸🇪/);assert.match(html,/🇺🇸/);
assert.equal((html.match(/class="focus-toolbar"/g)||[]).length,1);
assert.match(html,/data-stock-focus/);assert.match(html,/data-market-reset/);
assert.match(html,/class="focus-help muted" hidden/);
assert.match(html,/class="focus-market focus-single"><div/);assert.match(html,/class="focus-market focus-wide"/);
assert.match(html,/focus-assets/);
f.open.add("market-focus-info");assert.match(f.marketFocus([idx],idx),/aria-expanded="true" title="Market and stock focus information"/);
assert.doesNotMatch(f.marketFocus([idx],idx),/data-stock-focus/);
}
{
const f=new Card(),start="2026-12-06T00:00:00Z",current="2026-12-07T00:00:00Z",target="2026-12-10T00:00:00Z";
f.champPeriod="season";
const s={state:"catching_up",attributes:{mode:"persistent_preseason",as_of:current,target_as_of:target,tables:{season:{start,as_of:current,standings:[{strategy:"cash_only",rank:1,return_pct:0,equity:10000}]}}}};
f.preseason=()=>s;assert.match(f.championship(),/PERSISTENT PRESEASON/);assert.doesNotMatch(f.championship(),/RECORDED REPLAY/);
assert.match(f.champCatchup(s),/96 \/ 384 intervals/);assert.match(f.champCatchup(s),/aria-valuenow="25"/);
assert.doesNotMatch(f.champCatchup({...s,attributes:{as_of:current,target_as_of:target}}),/role="progressbar"/);
assert.equal(f.champCatchup({...s,state:"active"}),"");
s.attributes.mode="recorded_replay";assert.match(f.championship(),/RECORDED REPLAY/);
}
const source=fs.readFileSync("custom_components/market_insights/www/market-insights-card.js","utf8");
assert.doesNotMatch(source,/section\("strategy","Strategy Championship"/);
assert.doesNotMatch(source,/\.focus-assets>\.asset\{[^}]*max-width:250px/);
assert.match(source,/@container\(min-width:1440px\)\{\.focus-groups\{grid-template-columns:repeat\(4/);
assert.match(source,/\.focus-market\.focus-full\{grid-column:1\/-1\}/);

// b21-dev1: native-currency detail history reads the persistent ledger, with
// explicit fallback and strict source/point validation; no history is merged.
(async()=>{
  const f=new Card(), id="sensor.marketinsights_btc_price";
  f.render=()=>{};
  f.config={entities:[id]};
  const end=Date.now()-1000,start=end-24*3600000;
  const stamp=t=>new Date(t).toISOString();
  const point=(t,v)=>({t:stamp(t),v,received_at:stamp(t+100)});
  const data={schema:1,storage:"quote_ledger",instrument_id:"crypto:bitcoin",currency:"SEK",source:"coingecko",hours:24,start:stamp(start),end:stamp(end),resolution:"observed",sample_count:2,point_count:2,first_observed_at:stamp(start+1000),last_observed_at:stamp(end-1000),points:[point(start+1000,100),point(end-1000,105)]};
  const calls=[];
  f._hass={states:{[id]:state(id,105,{instrument_id:"crypto:bitcoin",coin_id:"bitcoin",source:"coingecko",unit_of_measurement:"SEK",price_usd:10})},callApi:async(method,path)=>{
    calls.push(path);
    if(path.startsWith("market_insights/local_history?"))return data;
    throw Error("Unexpected Recorder request");
  }};
  f.selected=id;
  const series=f.ledgerSeries(id);
  assert.equal(series.source,"coingecko");
  assert.equal(f.validateLedgerHistory(data,series,24).points.length,2);
  assert.throws(()=>f.validateLedgerHistory({...data,currency:"USD"},series,24));
  assert.throws(()=>f.validateLedgerHistory({...data,source:"twelve_data"},series,24));
  assert.throws(()=>f.validateLedgerHistory({...data,points:[data.points[0],data.points[0]]},series,24));
  assert.throws(()=>f.validateLedgerHistory({...data,last_observed_at:stamp(end+1)},series,24));
  assert.throws(()=>f.validateLedgerHistory({...data,sample_count:3},series,24));
  await f.loadHistory(true);
  assert.equal(calls.length,1);
  assert.match(calls[0],/instrument_id=crypto%3Abitcoin/);
  assert.equal(f.history.length,2);
  assert.match(f.historySource,/MarketInsights SQLite/);
  assert.match(f.historyCoverageText(),/2 lagrade observationer/);
  await f.loadHistory();
  assert.equal(calls.length,1);
  assert.match(f.historySource,/MarketInsights SQLite/);
  f._hass.callApi=async(method,path)=>{
    calls.push(path);
    if(path.startsWith("market_insights/local_history?"))return {...data,point_count:0,sample_count:0,points:[],first_observed_at:null,last_observed_at:null};
    return [[state(id,105,{observed_at:stamp(end-1000)})]];
  };
  await f.loadHistory(true);
  assert.match(calls.at(-1),/^history\/period\//);
  assert.match(f.historySource,/HA Recorder.*SQLite/);
  assert.equal(f.history.length,1);
  assert.equal(f.historyCoverageText(),"");
  f.historyCurrency="USD";
  assert.equal(f.ledgerSeries(id).storage,"chart_currency");
  const oldCount=calls.length;
  await f.loadHistory(true);
  assert.equal(calls.length,oldCount+2);
  assert.match(calls.at(-1),/^history\/period\//);
  assert.match(f.historySource,/HA Recorder.*SQLite/);
  f.historyCurrency="SEK";
  // A stale local response cannot overwrite a later currency/selection request.
  let complete;
  f._hass.callApi=()=>new Promise(resolve=>{complete=resolve;});
  const pending=f.loadHistory(true);
  f.request++;
  f.history=[{t:end,v:777}];
  complete(data);
  await pending;
  assert.equal(f.history[0].v,777);
  console.log("Local history frontend regressions passed");
})().catch(err=>{console.error(err);process.exitCode=1;});

// b21-dev2: real points share a single timeline for chart, axis and pointer.
{
  const f=new Card();f.render=()=>{};
  const us="sensor.us_stock",jp="sensor.jp_stock",btc2="sensor.btc",fx2="sensor.fx",hk="sensor.hk_index";
  f._hass={states:{
    [us]:state(us,100,{instrument_id:"equity:XNAS:AVGO",market_id:"US",interval_minutes:30,unit_of_measurement:"USD"}),
    [jp]:state(jp,100,{instrument_id:"equity:XTKS:7203",market_id:"JP",interval_minutes:15,unit_of_measurement:"JPY"}),
    [btc2]:state(btc2,100,{instrument_id:"crypto:bitcoin",coin_id:"bitcoin",interval_minutes:15,unit_of_measurement:"SEK"}),
    [fx2]:state(fx2,100,{instrument_id:"fx:USD:SEK",interval_minutes:30,unit_of_measurement:"SEK"}),
    [hk]:state(hk,100,{instrument_id:"index:^HSI",market_id:"HK",interval_minutes:15,unit_of_measurement:"pts"}),
  }};
  const H=3600000,M=60000,p=(t,v=100)=>({t:Date.parse(t),v});
  const bars=(start,end,step=30*M)=>{
    const rows=[];for(let t=Date.parse(start);t<=Date.parse(end);t+=step)rows.push({t,v:100+rows.length/10});
    return rows;
  };
  const full=[...bars("2026-12-11T14:30:00Z","2026-12-11T21:00:00Z"),...bars("2026-12-14T14:30:00Z","2026-12-14T21:00:00Z")];
  const initial=JSON.stringify(full);
  const cal=f.chartTimeline(us,full,"calendar","observed"),tr=f.chartTimeline(us,full,"trading","observed");
  assert.equal(cal.gaps.length,1);assert.equal(tr.gaps.length,1);
  assert.equal(tr.gaps[0].kind,"outside");assert.equal(tr.gaps[0].regular,0);assert.equal(tr.segments.length,2);
  assert.ok(Math.abs((cal.gaps[0].end-cal.gaps[0].start)/cal.span-.8343949)<.001);
  assert.ok((tr.gaps[0].end-tr.gaps[0].start)/tr.span<.04);
  assert.equal(tr.gaps[0].end-tr.gaps[0].start,30*M);
  assert.equal(tr.entries.length,full.length);assert.equal(JSON.stringify(full),initial);
  const middle=tr.x((tr.gaps[0].start+tr.gaps[0].end)/2);
  assert.equal(f.chartHit(tr,middle).gap.kind,"outside");
  for(const entry of tr.entries)assert.equal(f.chartHit(tr,tr.x(entry.u)).entry.point.t,entry.point.t);
  for(const label of f.chartAxisLabels(tr,t=>String(t))){
    assert.ok(tr.entries.some(e=>e.point.t===Number(label.label)&&tr.x(e.u)===label.x));
  }
  f.selected=us;f.history=full;f.period=168;
  assert.match(f.chart(),/data-chart-gap="outside"/);assert.match(f.chart(),/Handelstid/);
  assert.equal((f.chart().match(/<polyline/g)||[]).length,2);
  assert.match(f.chartTimeControls(),/data-chart-time="trading" class="active"/);
  f.setChartTime("calendar");assert.match(f.chartTimeControls(),/data-chart-time="calendar" class="active"/);
  assert.match(f.chart(),/Kalendertid/);f.setChartTime("trading");
  // A full missing weekday remains at real reference-session duration.
  const interrupted=[p("2026-12-11T21:00:00Z"),p("2026-12-15T14:30:00Z")];
  const missing=f.chartTimeline(us,interrupted,"trading","observed").gaps[0];
  assert.equal(missing.kind,"missing");assert.equal(missing.regular,6.5*H);assert.equal(missing.end-missing.start,7*H);
  assert.equal(f.chartTimeline(us,[p("2026-12-14T15:00:00Z"),p("2026-12-14T18:00:00Z")],"trading","observed").gaps[0].compressed,false);
  // An extended-hours endpoint does not authorize compressing that interval.
  const ext=f.chartTimeline(us,[p("2026-12-14T10:00:00Z"),p("2026-12-14T14:30:00Z")],"trading","observed").gaps[0];
  assert.equal(ext.kind,"unknown");assert.equal(ext.compressed,false);
  // US DST changes independently of European DST.
  const dst=f.regularWindows(us,Date.parse("2026-03-06T00:00:00Z"),Date.parse("2026-03-10T00:00:00Z"));
  assert.ok(dst.some(w=>w[0]===Date.parse("2026-03-06T14:30:00Z")));
  assert.ok(dst.some(w=>w[0]===Date.parse("2026-03-09T13:30:00Z")));
  const tokyo=f.chartTimeline(jp,[p("2026-12-14T02:30:00Z"),p("2026-12-14T03:30:00Z"),p("2026-12-14T03:45:00Z")],"trading","observed");
  assert.equal(tokyo.gaps[0].kind,"outside");assert.equal(tokyo.gaps[0].off,H);assert.equal(tokyo.gaps[0].end-tokyo.gaps[0].start,15*M);
  const hkg=f.chartTimeline(hk,[p("2026-12-14T04:00:00Z"),p("2026-12-14T05:00:00Z")],"trading","observed");
  assert.equal(hkg.gaps[0].kind,"outside");
  // No hidden outages for continuously trading crypto, or unverified FX sessions.
  const gapPts=[p("2026-12-14T00:00:00Z"),p("2026-12-14T00:15:00Z"),p("2026-12-14T04:15:00Z"),p("2026-12-14T04:30:00Z")];
  const continuous=f.chartTimeline(btc2,gapPts,"trading","observed");
  assert.equal(continuous.mode,"calendar");assert.equal(continuous.gaps[0].kind,"missing");assert.equal(continuous.gaps[0].end-continuous.gaps[0].start,4*H);assert.equal(continuous.segments.length,2);
  assert.equal(f.chartTimeline(fx2,gapPts,"trading","observed").gaps[0].kind,"unknown");
  f.selected=btc2;f.history=gapPts;assert.match(f.chart(),/data-chart-gap="missing"/);assert.equal(f.chartTimeControls(),"");
  f.sparkPoints[btc2]=gapPts;assert.equal((f.sparkline(btc2).match(/<polyline/g)||[]).length,2);
  // Last-per-hour samples can be nearly two hours apart despite adjacent occupied buckets.
  const jitter=[p("2026-12-14T14:01:00Z"),p("2026-12-14T15:59:00Z"),p("2026-12-14T17:10:00Z")];
  assert.equal(f.chartTimeline(btc2,jitter,"calendar","last_per_utc_hour").gaps.length,1);
  // Date-only closes preserve real dates and missing weekdays, even over holidays.
  const dates=["2026-12-11","2026-12-14","2026-12-16"].map((day,i)=>({...p(day+"T00:00:00Z",100+i),day}));
  const d=f.chartTimeline(us,dates,"trading","exchange_daily");
  assert.equal(d.gaps[0].kind,"outside");assert.equal(d.gaps[0].split,false);assert.equal(d.gaps[0].end-d.gaps[0].start,24*H);
  assert.equal(d.gaps[1].kind,"missing");assert.equal(d.gaps[1].split,true);assert.equal(d.segments.length,2);
  assert.equal(f.chartHit(d,d.x(d.entries[1].u)).entry.point.day,"2026-12-14");
  console.log("Trading-time and gap regressions passed");
}

// b21-dev3: completed exchange-date cache, source fallback and causal conversion.
(async()=>{
  const f=new Card();f.render=()=>{};
  const id="sensor.marketinsights_aapl_price";
  f._hass={states:{[id]:state(id,100,{instrument_id:"equity:XNAS:AAPL",symbol:"AAPL",source:"twelve_data",equity_mode:"hybrid",unit_of_measurement:"USD",price_sek:1000})}};
  f.selected=id;f.period=720;f.historyCurrency="USD";
  const data={schema:1,storage:"daily_cache",source:"easy_stock",resolution:"exchange_daily",instrument_id:"equity:XNAS:AAPL",currency:"USD",hours:720,start_date:"2026-11-18",end_date_exclusive:"2026-12-18",identity_status:"unverified_exchange_and_type",adjustment_status:"unknown",coverage:{basis:"reference_weekdays_not_exchange_calendar",expected:22,observed:2},point_count:2,points:[{date:"2026-12-16",close:99},{date:"2026-12-17",close:100}]};
  const daily=f.dailySeries(id);
  assert.equal(f.validateDailyHistory(data,daily,720).points.length,2);
  assert.throws(()=>f.validateDailyHistory({...data,currency:"SEK"},daily,720));
  assert.throws(()=>f.validateDailyHistory({...data,points:[data.points[0],{date:"2026-12-18",close:100}]},daily,720));
  let calls=[];
  f._hass.callApi=async(method,path)=>{calls.push(path);return data;};
  await f.loadHistory(true);
  assert.equal(calls.length,1);assert.match(calls[0],/daily_chart/);
  assert.equal(f.historyResolution,"exchange_daily");
  assert.match(f.historyCoverageText(),/2\/22 referensvardagar/);
  f._hass.callApi=async(method,path)=>{calls.push(path);if(path.includes("market_insights/"))throw Error("Unavailable");return [[]];};
  await f.loadHistory(true);
  assert.match(calls.at(-1),/^history\/period\//);
  assert.match(f.historySource,/dagshistorik saknas/);
  f.historyCurrency="SEK";assert.equal(f.dailySeries(id),null);
  const series=f.ledgerSeries(id);assert.equal(series.converted,true);
  const end=Date.now(),start=end-24*3600000,stamp=t=>new Date(t).toISOString();
  const t=end-3600000;
  const point={t:stamp(t),received_at:stamp(t+60000),v:1000,native_v:100,fx_rate:10,fx_observed_at:stamp(t-600000),fx_received_at:stamp(t-300000)};
  const converted={schema:1,storage:"quote_ledger",source:"twelve_data",instrument_id:series.instrument,currency:"SEK",resolution:"observed",hours:24,start:stamp(start),end:stamp(end),first_observed_at:point.t,last_observed_at:point.t,sample_count:1,point_count:1,conversion:{method:"prior_observed_fx",pair:"USD/SEK",native_currency:"USD",max_age_minutes:60,input_count:2,matched_count:1},points:[point]};
  assert.equal(f.validateLedgerHistory(converted,series,24).coverage.conversion.matched_count,1);
  assert.throws(()=>f.validateLedgerHistory({...converted,points:[{...point,fx_received_at:stamp(end)}]},series,24));
  console.log("Daily and currency frontend regressions passed");
})().catch(err=>{console.error(err);process.exitCode=1;});

// b21-dev4: group summaries and individual cards use identical session evidence.
{
  const f=new Card(),now=Date.parse("2026-12-18T16:00:00Z");
  const stamp=new Date(now-60000).toISOString();
  const ids=["sensor.se","sensor.jp","sensor.gb","sensor.us","sensor.de","sensor.hk","sensor.bad"];
  const mk=(id,market,session,extra={})=>state(id,100,{instrument_id:"index:"+id,market_id:market,symbol:id,unit_of_measurement:"pts",source:"easy_stock",received_at:stamp,source_state_updated_at:stamp,interval_minutes:15,provider_status:"ok",market_session_state:session,market_session_basis:"provider_reported",...extra});
  f._hass={states:{
    [ids[0]]:mk(ids[0],"SE","closed"),
    [ids[1]]:mk(ids[1],"JP","closed",{source_state_updated_at:new Date(now-28*3600000).toISOString()}),
    [ids[2]]:mk(ids[2],"GB","unknown",{market_state:"REGULAR"}),
    [ids[3]]:mk(ids[3],"US","pre_market"),
    [ids[4]]:mk(ids[4],"DE","closed_weekend",{source:"yahoo_finance",market_session_basis:"provider_session_bounds"}),
    [ids[5]]:mk(ids[5],"HK","post_market"),
    [ids[6]]:mk(ids[6],"US","open",{provider_status:"error"}),
  }};
  const group=k=>f.marketGroups(ids,now).find(g=>g.key===k);
  assert.equal(group("SE").summary,"1 closed");assert.equal(f.marketStatus(ids[0],now),"CLOSED (provider)");
  assert.equal(group("JP").summary,"1 stale/unknown");assert.equal(f.marketStatus(ids[1],now),"SESSION UNKNOWN · stale · last CLOSED");
  assert.match(f.sessionBadge(ids[1],now),/Senast rapporterat: CLOSED/);
  assert.match(f.sessionBadge(ids[1],now),/Källans HA-tid/);
  const old=f._hass.states[ids[1]].attributes;
  old.market_session_basis="none";old.market_session_state="unknown";
  old.market_last_reported_state="CLOSED";old.market_last_reported_time_kind="ha_state_update";
  old.market_last_reported_source_at=old.source_state_updated_at;
  assert.equal(f.focusEvidence(ids[1],now),"unknown");
  assert.match(f.marketStatus(ids[1],now),/last CLOSED/);
  old.market_last_reported_source_at=new Date(now+60000).toISOString();
  assert.doesNotMatch(f.marketStatus(ids[1],now),/last CLOSED/);
  old.market_last_reported_source_at=old.source_state_updated_at;

  assert.equal(group("GB").summary,"1 unknown");assert.equal(f.focusEvidence(ids[2],now),"unknown");
  assert.match(group("US").summary,/1 pre · 1 unknown/);assert.equal(f.marketStatus(ids[3],now),"PRE-MARKET (provider)");
  assert.equal(group("DE").summary,"1 outside");assert.equal(f.marketStatus(ids[4],now),"OUTSIDE (reported session)");
  assert.equal(group("HK").summary,"1 post");assert.match(f.sessionBadge(ids[5],now),/session-extended/);
  assert.equal(f.focusEvidence(ids[6],now),"unknown");
  f._hass.states[ids[0]].state="unavailable";
  assert.equal(group("SE").summary,"1 unavailable");assert.equal(f.marketStatus(ids[0],now),"UNAVAILABLE");
  assert.match(f.tiles([ids[1]],null,now),/SESSION UNKNOWN · stale/);
  assert.doesNotMatch(f.tiles([ids[1]],null,now),/>CLOSED \(provider\)</);
}

// Watchlist: no implicit search, no duplicate/over-capacity mutation, correct
// type, authoritative POST result survives a temporary reload-related GET error.
(async()=>{
  const f=new Card();f.render=()=>{};f.tab="Watchlist";
  const avgo={id:"AVGO",symbol:"AVGO",name:"Broadcom Inc.",mic_code:"XNGS"};
  const aapl={id:"AAPL",symbol:"AAPL",name:"Apple"};
  const zkj={id:"polyhedra-network",symbol:"ZKJ",name:"Polyhedra Network"};
  const btcRow={id:"bitcoin",symbol:"BTC",name:"Bitcoin"};
  let calls=[],failRead=false;
  f._hass={user:{is_admin:true},callApi:async(method,path,body)=>{
    calls.push({method,path,body});
    if(method==="POST")return {watchlist:[zkj],stocks:body.action==="add"?[avgo]:[]};
    if(path.includes("?type=stock"))return {results:[avgo,aapl]};
    if(path.includes("?type=crypto"))return {results:[btcRow,zkj]};
    if(failRead)throw Error("Reload in progress");
    return {watchlist:[zkj],stocks:[],core:["bitcoin"],limit:20,twelve_limit:8,twelve_count:7};
  }};
  const initial=f.watchWorkspace();assert.match(initial,/USA \/ Nasdaq/);assert.match(initial,/Sverige \/ Stockholm/);assert.match(initial,/Sök kryptovalutor/);
  assert.match(initial,/data-watch-search disabled/);assert.equal(calls.length,0);
  await f.loadWatchlist();assert.equal(f.watchReady,true);assert.match(f.watchWorkspace(),/1 \/ 20/);
  assert.equal(calls.length,1);
  f.setWatchType("stock");assert.equal(calls.length,1);assert.match(f.watchWorkspace(),/Sök aktier/);assert.match(f.watchWorkspace(),/7 \/ 8/);
  f.watchQuery="A";await f.searchWatch();assert.equal(calls.length,1);
  f.watchQuery="AVGO";await f.searchWatch();assert.equal(calls.at(-1).path,"market_insights/watchlist?type=stock&query=AVGO");
  assert.match(f.watchWorkspace(),/Sökresultat/);assert.match(f.watchWorkspace(),/Broadcom Inc/);
  await f.changeWatch("add","AVGO");assert.deepEqual(JSON.parse(JSON.stringify(calls.at(-1).body)),{action:"add",id:"AVGO",type:"stock"});
  assert.equal(f.watchType,"stock");assert.equal(f.twelveCount,8);assert.match(f.watchWorkspace(),/8 \/ 8/);
  assert.match(f.watchWorkspace(),/✓ Bevakas/);assert.match(f.watchWorkspace(),/Sparat/);assert.match(f.watchWorkspace(),/data-overview-coin="equity:XNAS:AVGO"/);
  let count=calls.length;await f.changeWatch("add","AVGO");await f.changeWatch("add","AAPL");assert.equal(calls.length,count);
  failRead=true;await f.loadWatchlist();assert.equal(f.watchSaved("AVGO"),true);assert.match(f.watchWorkspace(),/Tidigare sparad lista behålls/);
  await f.changeWatch("remove","AVGO");assert.equal(f.watchSaved("AVGO"),false);assert.equal(f.twelveCount,7);
  f.setWatchType("crypto");assert.equal(f.watchSearched,null);assert.equal(f.watchResults.length,0);
  f.watchQuery="bitcoin";await f.searchWatch();assert.match(f.watchWorkspace(),/Basvaluta/);
  count=calls.length;await f.changeWatch("add","bitcoin");await f.changeWatch("add",zkj.id);assert.equal(calls.length,count);
  f._hass.user.is_admin=false;await f.changeWatch("remove",zkj.id);assert.equal(calls.length,count);assert.match(f.watchWorkspace(),/Administratör krävs/);
  f._hass.user.is_admin=true;
  let resolveSearch;f._hass.callApi=()=>new Promise(resolve=>{resolveSearch=resolve;});
  f.watchQuery="new";const pending=f.searchWatch();f.watchQuery="different";f.setWatchType("stock");assert.equal(f.watchType,"crypto");
  resolveSearch({results:[zkj]});await pending;assert.equal(f.watchSearched,null);assert.equal(f.watchResults.length,0);
  console.log("Compact market and Watchlist frontend regressions passed");
})().catch(err=>{console.error(err);process.exitCode=1;});

// The session display ages even without new HA states. The timer never calls
// the provider, starts only once and is cleaned up when the card disconnects.
{
  const f=new Card(),now=Date.parse("2026-12-18T16:00:00Z");
  f.config={entities:[stock]};f.tab="Stocks";
  f._hass={states:{[stock]:state(stock,100,{instrument_id:"equity:XNAS:AAPL",symbol:"AAPL",unit_of_measurement:"USD",source:"twelve_data",market_session_state:"open",market_session_basis:"provider_reported",provider_status:"ok",received_at:new Date(now).toISOString(),interval_minutes:15})},callApi(){throw Error("Unexpected polling");}};
  let renderCount=0;f.render=()=>{renderCount++;};
  f.lastSessionSignature=f.sessionSignature(now);
  f.refreshSessionStatus(now+60*1000);assert.equal(renderCount,0);
  f.refreshSessionStatus(now+46*60000);assert.equal(renderCount,1);
  let started=0,stopped=0;
  context.setInterval=(_,delay)=>{assert.equal(delay,60000);started++;return 123;};
  context.clearInterval=timer=>{assert.equal(timer,123);stopped++;};
  f.connectedCallback();f.connectedCallback();assert.equal(started,1);
  f.disconnectedCallback();f.disconnectedCallback();assert.equal(stopped,1);
  delete context.setInterval;delete context.clearInterval;
}

// Exercise the entire render path with index fixtures and a saved watchlist,
// not just the individual markup helpers.
{
  const f=new Card();f.shadowRoot={querySelector:()=>null,querySelectorAll:()=>[]};
  const now=new Date().toISOString();
  const ids=["^OMX","^N225","^FTSE","^HSI","^GDAXI","^GSPC"].map((symbol,i)=>"sensor.mi_idx_"+i);
  f.config={entities:ids};f._hass={states:{}};
  const markets=["SE","JP","GB","HK","DE","US"],symbols=["^OMX","^N225","^FTSE","^HSI","^GDAXI","^GSPC"];
  ids.forEach((id,i)=>{f._hass.states[id]=state(id,1000+i,{instrument_id:"index:"+symbols[i],index_name:markets[i],symbol:symbols[i],market_id:markets[i],unit_of_measurement:"pts",source:"easy_stock",market_session_basis:"provider_reported",market_session_state:"closed",source_state_updated_at:now,received_at:now,interval_minutes:15});f.sparkPoints[id]=[{t:0,v:100},{t:900000,v:101}];});
  f.tab="Indices";f.marketMode="all";f.selected=ids[0];f.render();
  assert.equal((f.shadowRoot.innerHTML.match(/class="focus-market focus-single"/g)||[]).length,6);
  assert.equal((f.shadowRoot.innerHTML.match(/data-entity="sensor.mi_idx_/g)||[]).length,6);
  assert.match(f.shadowRoot.innerHTML,/focus-market.focus-single .asset-quote/);
  f.tab="Watchlist";f.watchReady=true;f.watchType="stock";f.stockRows=[{id:"AVGO",symbol:"AVGO",name:"Broadcom"}];f.twelveCount=7;f.twelveLimit=8;
  f.render();assert.match(f.shadowRoot.innerHTML,/Sök aktier/);assert.match(f.shadowRoot.innerHTML,/7 \/ 8/);
  assert.match(f.shadowRoot.innerHTML,/data-watch-action="remove" data-watch-id="AVGO"/);
  assert.doesNotMatch(f.shadowRoot.innerHTML,/class="focus-market focus-single"/);
}

// Filled combined-action badges use their signal, never the price-change colour.
// The same markup is shared by compact market tiles and Signals headers.
{
  const f=new Card();f.shadowRoot={querySelector:()=>null,querySelectorAll:()=>[]};
  f.config={entities:[btc,stock]};f.tab="Overview";
  const analysis={status:"ready",signals:[{strategy:"combined",action:"buy",reason:"test"}]};
  f._hass={states:{[btc]:state(btc,100,{coin_id:"bitcoin",symbol:"BTC",unit_of_measurement:"SEK",price_usd:10}),[stock]:state(stock,100,{instrument_id:"equity:XNAS:AAPL",symbol:"AAPL",unit_of_measurement:"USD",technical_analysis:analysis})}};
  f.preseason=()=>({attributes:{analysis:{"crypto:bitcoin":analysis}}});
  f.trends[btc]=-2;
  for(const [action,css] of [["buy","up"],["sell","down"],["hold","muted"]]){
    analysis.signals[0].action=action;
    const badge=new RegExp('class="signalbadge '+css+'"[^>]*>'+action.toUpperCase()+'</span>');
    for(const id of [btc,stock]){
      assert.match(f.signalBadge(id),badge);
      assert.match(f.tiles([id],id),badge);
      assert.match(f.compactSignalCard(id,analysis),badge);
    }
  }
  analysis.signals[0].action="buy";
  for(const [status,label] of [["warming_up","WARMING UP"],["insufficient_coverage","DATA GAPS"],["stale","STALE"],["stale_or_future","STALE / MISSING"],["unavailable","NO SIGNAL"]]){
    analysis.status=status;
    for(const id of [btc,stock]){
      assert.match(f.signalBadge(id),new RegExp('class="signalbadge muted"[^>]*>'+label+'</span>'));
      assert.doesNotMatch(f.signalBadge(id),/signalbadge (?:up|down)/);
    }
  }
  analysis.status="ready";
  f._hass.states[stock].state="unavailable";
  assert.match(f.signalBadge(stock),/signalbadge muted"[^>]*>STALE \/ MISSING/);
  f.render();
  assert.match(f.shadowRoot.innerHTML,/\.signalbadge\.up\{background:#32d583;border-color:#32d583;color:#09251a\}/);
  assert.match(f.shadowRoot.innerHTML,/\.signalbadge\.down\{background:#f05b60;border-color:#f05b60;color:#28090c\}/);
  console.log("Combined signal badge regressions passed");
}

// The selected market owns the full-width chart. Verify the complete render
// order, one chart/analysis instance, selection changes and header shortcuts.
{
  const f=new Card();f.shadowRoot={querySelector:()=>null,querySelectorAll:()=>[]};
  const jp="sensor.mi_japan",de="sensor.mi_germany",now=new Date().toISOString();
  f.config={entities:[btc,stock,fx,idx,jp,de]};
  const quote=(id,instrument,symbol,market,unit)=>state(id,100,{instrument_id:instrument,symbol,market_id:market,unit_of_measurement:unit,source:"twelve_data",received_at:now,provider_status:"ok",market_session_state:"open",market_session_basis:"provider_reported",interval_minutes:30});
  f._hass={states:{
    [btc]:state(btc,100,{coin_id:"bitcoin",symbol:"BTC",unit_of_measurement:"SEK",price_usd:10}),
    [stock]:quote(stock,"equity:XNAS:AAPL","AAPL","US","USD"),
    [fx]:quote(fx,"fx:USD:SEK","USD/SEK","FX","SEK"),
    [idx]:quote(idx,"index:^OMX","^OMX","SE","pts"),
    [jp]:quote(jp,"index:^N225","^N225","JP","pts"),
    [de]:quote(de,"index:^GDAXI","^GDAXI","DE","pts")
  }};
  let loads=0;f.loadHistory=()=>{loads++;};f.loadTrends=()=>{};
  const html=()=>f.shadowRoot.innerHTML;
  const pos=marker=>{const i=html().indexOf(marker);assert.ok(i>=0,"Missing "+marker);return i;};
  const market=key=>'data-market-toggle="'+key+'"';
  const detail=key=>'class="focus-detail" data-detail-market="'+key+'"';
  const singleDetail=key=>{
    assert.equal((html().match(/class="focus-detail" data-detail-market=/g)||[]).length,1);
    assert.equal((html().match(/data-detail-close title=/g)||[]).length,1);
    assert.match(html(),/\.focus-detail\{grid-column:1\/-1;min-width:0\}/);
    return pos(detail(key));
  };
  f.marketMode="all";f.tab="Overview";f.choose(btc);
  f.history=[{t:Date.now()-900000,v:100},{t:Date.now(),v:102}];f.render();
  assert.ok(pos(market("CRYPTO"))<singleDetail("CRYPTO"));
  assert.ok(singleDetail("CRYPTO")<pos('<details data-section="analysis"'));
  assert.ok(pos('<details data-section="analysis"')<pos(market("US")));
  assert.equal((html().match(/class="chartwrap"/g)||[]).length,1);
  assert.equal((html().match(/<details data-section="analysis"/g)||[]).length,1);
  f.chartPanel="diagnostics";f.render();
  assert.ok(singleDetail("CRYPTO")<pos('class="desktop with-support"'));
  assert.ok(pos('class="desktop with-support"')<pos(market("US")));
  assert.match(html(),/Kursens tidsstämpel/);
  f.choose(stock);
  assert.ok(pos(market("US"))<singleDetail("US"));
  assert.ok(singleDetail("US")<pos('<details data-section="analysis"'));
  assert.doesNotMatch(html(),/data-detail-market="CRYPTO"/);
  f.choose(stock);assert.equal(f.detailOpen,false);
  assert.doesNotMatch(html(),/class="focus-detail" data-detail-market=/);
  assert.equal((html().match(/<details data-section="analysis"/g)||[]).length,1);
  // FX header charts are detached, before unrelated market tiles.
  f.openFx(fx);assert.ok(singleDetail("FX")<pos('class="focus-groups"'));
  f.switchTab("Indices");f.marketMode="manual";f.marketManual.JP=false;
  f.choose(jp);
  assert.match(html(),/data-market-toggle="JP" data-expanded="true"/);
  assert.ok(pos(market("JP"))<singleDetail("JP"));
  assert.ok(pos(market("DE"))<pos(market("JP")));
  assert.doesNotMatch(html(),/<details data-section="analysis"/);
  // Select an earlier singleton; following market remains after the chart.
  f.choose(idx);assert.ok(pos(market("SE"))<singleDetail("SE"));
  assert.ok(singleDetail("SE")<pos(market("DE")));
  f.chartPanel="diagnostics";const request=f.request;
  f.toggleMarketSection("SE",false);
  assert.equal(f.detailOpen,false);assert.equal(f.chartPanel,null);assert.equal(f.request,request+1);
  assert.match(html(),/data-market-toggle="SE" data-expanded="false"/);
  assert.doesNotMatch(html(),/class="focus-detail" data-detail-market=/);
  f.choose(idx);assert.match(html(),/data-market-toggle="SE" data-expanded="true"/);
  singleDetail("SE");
  // Automatic session ordering still anchors to the selected instrument.
  f.marketMode="auto";f._hass.states[idx].attributes.market_session_state="closed";
  f.render();assert.ok(pos(market("DE"))<pos(market("SE")));
  assert.ok(pos(market("SE"))<singleDetail("SE"));
  f.switchTab("Signals");assert.doesNotMatch(html(),/class="focus-detail" data-detail-market=/);
  assert.ok(loads>=6);
  console.log("Anchored market detail regressions passed");
}

// Supplemental gap-aware monitoring stays separate from strict simulation.
{
  const f=new Card();f.config={entities:[btc,stock]};
  const now=Date.now(),end=Math.floor(now/900000)*900000,iso=n=>new Date(n).toISOString();
  const m={model_version:"crypto-monitor-0.2.0",monitoring_only:true,simulation_only:true,
    status:"degraded",observations:96,required_observations:96,coverage:96/97,
    window_buckets:97,window_minutes:1455,window_start:iso(end-97*900000),missing_buckets:[iso(end-17*900000)],max_consecutive_gaps:1,
    timeframe:"15m · adaptive monitoring",currency:"SEK",window_end:iso(end),
    latest_observed_at:iso(end-1000),latest_received_at:iso(end-500),computed_at:iso(now),
    signals:[{strategy:"combined",action:"buy",reason:"test"},{strategy:"rsi",action:"sell",reason:"test"}]};
  const strict={status:"warming_up",observations:16,required_observations:96,
    quality:{status:"data_gaps",observed_buckets:95,window_buckets:96,internal_or_trailing_gaps:1,recovery_remaining_buckets:80},
    signals:[{strategy:"combined",action:"blocked",reason:"warming_up"},{strategy:"buy_hold",action:"blocked",reason:"warming_up"}],monitoring:m};
  f._hass={states:{[btc]:state(btc,100,{coin_id:"bitcoin",symbol:"BTC",unit_of_measurement:"SEK"}),
    [stock]:state(stock,100,{symbol:"AAPL",unit_of_measurement:"USD",technical_analysis:{status:"ready",signals:[{strategy:"combined",action:"hold"}]}})}};
  f.preseason=()=>({attributes:{analysis:{"crypto:bitcoin":strict}}});
  assert.equal(f.analysisFor(btc),strict);
  assert.equal(f.displayAnalysisFor(btc,now).status,"degraded");
  assert.match(f.signalBadge(btc),/signalbadge up"[^>]*>BUY · DEGRADED/);
  const html=f.signalCenter();
  assert.match(html,/96 \/ 96 obs/);
  assert.match(html,/98.97% coverage/);
  assert.match(html,/24h 15m · 1 gap/);
  assert.doesNotMatch(html,/Strict 24h window 95 \/ 96/);
  assert.match(f.technical(btc),/Strict 24h window buckets/);
  assert.match(f.technical(btc),/Remaining contiguous buckets/);
  assert.match(html,/class="monitoring-note"/);
  assert.match(html,/Experimental · Championship blocked/);
  assert.doesNotMatch(html,/buy hold/i);
  assert.match(f.technical(btc),/Experimental monitoring/);
  m.signals[0].action="sell";
  assert.match(f.signalBadge(btc),/signalbadge down"[^>]*>SELL · DEGRADED/);
  assert.equal(f.displayAnalysisFor(btc,now+1800001).status,"stale");
  m.latest_observed_at=iso(now-3600000);
  assert.match(f.signalBadge(btc),/STALE \/ MISSING/);
  assert.doesNotMatch(f.signalCenter(),/SELL · DEGRADED/);
  m.latest_observed_at=iso(end-1000);
  m.status="insufficient_coverage";
  assert.match(f.signalBadge(btc),/DATA GAPS/);
  m.status="degraded";
  m.max_consecutive_gaps=5;
  assert.match(f.signalBadge(btc),/DATA GAPS/);
  m.max_consecutive_gaps=1;
  m.window_buckets=121;
  assert.match(f.signalBadge(btc),/DATA GAPS/);
  m.window_buckets=97;
  m.status="insufficient_coverage";m.observations=95;m.window_buckets=120;m.window_minutes=1800;m.coverage=95/120;
  m.missing_buckets=Array.from({length:25},(_,i)=>iso(end-(i+2)*900000));
  assert.match(f.signalCenter(),/95 \/ 96 obs/);
  assert.match(f.signalCenter(),/79.17% coverage/);
  assert.doesNotMatch(f.signalCenter(),/SELL · DEGRADED/);
  m.status="degraded";m.observations=96;m.window_buckets=97;m.window_minutes=1455;m.coverage=96/97;m.missing_buckets=[iso(end-17*900000)];
  f._hass.states[btc].state="unavailable";
  assert.match(f.signalBadge(btc),/STALE \/ MISSING/);
  assert.equal(f.displayAnalysisFor(stock).status,"ready");
  // Quarter boundary: prior complete snapshot remains usable until the
  // next scheduled collection has had a bounded chance to complete.
  f._hass.states[btc].state="100";
  const cutoff=Date.parse("2026-12-20T10:45:00Z");
  const rollover=cutoff+900000;
  m.window_end=iso(cutoff);m.window_start=iso(cutoff-97*900000);
  m.latest_observed_at=iso(cutoff-600000);m.latest_received_at=iso(cutoff-599000);
  m.computed_at=iso(cutoff+300000);
  m.missing_buckets=[iso(cutoff-17*900000)];
  assert.equal(f.displayAnalysisFor(btc,rollover-1).awaiting_refresh,false);
  const pending=f.displayAnalysisFor(btc,rollover+120000);
  assert.equal(pending.status,"degraded");
  assert.equal(pending.awaiting_refresh,true);
  assert.match(f.monitoringNote(pending),/Awaiting refresh/);
  assert.notEqual(f.sessionSignature(rollover-1),f.sessionSignature(rollover+120000));
  assert.equal(f.displayAnalysisFor(btc,rollover+300001).status,"stale"); // quote >30m
  // Newer observed quote still cannot extend the scheduling grace beyond 7m.
  m.latest_observed_at=iso(cutoff-1000);m.latest_received_at=iso(cutoff-500);
  assert.equal(f.displayAnalysisFor(btc,rollover+419999).status,"degraded");
  assert.equal(f.displayAnalysisFor(btc,rollover+420000).status,"stale");
  assert.equal(f.displayAnalysisFor(btc,rollover+900000).status,"stale");
  // A backend-reported missing quote is never overridden during grace.
  m.status="stale_or_missing_latest";
  assert.equal(f.displayAnalysisFor(btc,rollover+120000).status,"stale_or_missing_latest");
  assert.ok(f.displayAnalysisFor(btc,rollover+120000).signals.every(x=>x.action==="blocked"));
  m.status="degraded";m.computed_at=iso(rollover+1000);
  assert.equal(f.displayAnalysisFor(btc,rollover+120000).status,"stale");
  // A new current-quarter snapshot clears the pending marker.
  m.window_end=iso(rollover);m.window_start=iso(rollover-97*900000);
  m.latest_observed_at=iso(rollover-600000);m.latest_received_at=iso(rollover-599000);
  m.computed_at=iso(rollover+300000);
  assert.equal(f.displayAnalysisFor(btc,rollover+301000).awaiting_refresh,false);
  assert.equal(f.displayAnalysisFor(btc,rollover+301000).status,"degraded");
  console.log("Gap-aware monitoring display regressions passed");
}

(async()=>{
  const f=new Card();f.render=()=>{};f.tab="Watchlist";
  const volvo={id:"VOLV-B.ST",symbol:"VOLV-B",name:"Volvo B",instrument_id:"equity:XSTO:VOLV-B"};
  const sandvik={id:"SAND.ST",symbol:"SAND",name:"Sandvik",instrument_id:"equity:XSTO:SAND"};
  let saved=[volvo],calls=[],failRead=false;
  f._hass={user:{is_admin:true},callApi:async(method,path,body)=>{
    calls.push({method,path,body});
    if(path.includes("?type=swedish"))return {results:[sandvik,volvo]};
    if(method==="POST"){
      assert.equal(body.type,"swedish");
      saved=body.action==="add"?[...saved,sandvik]:saved.filter(r=>r.id!==body.id);
    }else if(failRead)throw Error("Reload in progress");
    return {watchlist:[],stocks:[],swedish:saved,swedish_limit:20,international_enabled:true,core:[],limit:20,twelve_limit:8,twelve_count:8};
  }};
  await f.loadWatchlist();f.setWatchType("swedish");
  assert.match(f.watchWorkspace(),/1 \/ 20/);
  assert.match(f.watchWorkspace(),/equity:XSTO:VOLV-B/);
  assert.match(f.watchWorkspace(),/Inga Twelve Data-platser används/);
  f.watchQuery="Sand";await f.searchWatch();
  assert.equal(calls.at(-1).path,"market_insights/watchlist?type=swedish&query=Sand");
  await f.changeWatch("add","SAND.ST");assert.equal(f.watchSaved("SAND.ST"),true);
  assert.equal(f.twelveCount,8);assert.match(f.watchWorkspace(),/2 \/ 20/);
  assert.match(f.watchWorkspace(),/equity:XSTO:SAND/);
  failRead=true;await f.loadWatchlist();assert.equal(f.watchSaved("SAND.ST"),true);
  await f.changeWatch("remove","SAND.ST");assert.equal(f.watchSaved("SAND.ST"),false);
  assert.equal(f.watchSaved("VOLV-B.ST"),true);assert.equal(f.twelveCount,8);
  f.internationalEnabled=false;let n=calls.length;await f.changeWatch("add","SAND.ST");assert.equal(calls.length,n);
  assert.match(f.watchWorkspace(),/Aktivera international equities/);
  console.log("Swedish local Watchlist regressions passed");
})().catch(err=>{console.error(err);process.exitCode=1;});

// Calendar fallback never claims a provider-confirmed close or fresh quote.
{
  const f=new Card(),id="sensor.se_calendar",now=Date.parse("2026-12-28T20:58:00Z"),stamp=t=>new Date(t).toISOString();
  const a={instrument_id:"equity:XSTO:VOLV-B",market_id:"SE",source:"easy_stock",international_equity:true,unit_of_measurement:"SEK",interval_minutes:15,provider_status:"ok",market_session_state:"closed",market_session_basis:"provider_reported",received_at:stamp(now-60000),source_state_updated_at:"2026-12-28T16:20:00Z"};
  f._hass={states:{[id]:state(id,100,a)}};
  assert.match(f.marketStatus(id,now),/PLANERAT STÄNGT · ÄLDRE KÄLLDATA/);
  assert.equal(f.focusEvidence(id,now),"unknown");
  assert.match(f.marketGroups([id],now)[0].summary,/planerat stängda/);
  assert.equal(f.marketGroups([id],now)[0].status,"closed");
  assert.equal(f.marketExpanded(f.marketGroups([id],now)[0]),false);
  assert.match(f.sessionBadge(id,now),/inte bekräftade/);
  a.source_state_updated_at="2026-12-23T16:20:00Z";
  assert.match(f.marketStatus(id,now),/SESSION UNKNOWN · stale/);
  a.source_state_updated_at="2026-12-28T16:20:00Z";a.received_at=stamp(now-3600000);
  assert.match(f.marketStatus(id,now),/SESSION UNKNOWN · stale/);
  a.received_at=stamp(now-60000);a.provider_status="error";
  assert.match(f.marketStatus(id,now),/SESSION UNKNOWN/);
  assert.equal(f.previousSwedishDailySession(now),"2026-12-23");
  assert.equal(f.previousSwedishDailySession(Date.parse("2026-12-29T10:00:00Z")),"2026-12-28");
  assert.equal(f.previousSwedishDailySession(Date.parse("2028-01-02T10:00:00Z")),null);
  assert.equal(f.scheduledSession("JP",Date.parse("2026-12-28T03:00:00Z")).phase,"break");
}

// Manual override in Auto lasts until market status changes, without changing Manual mode.
{
  const f=new Card();let group={key:"SE",status:"closed",ids:[]};
  f.marketGroups=()=>[group];f.visibleEntities=()=>[];f.render=()=>{};
  assert.equal(f.marketExpanded(group),false);
  f.toggleMarketSection("SE",true);assert.equal(f.marketExpanded(group),true);
  group={...group,status:"active"};assert.equal(f.marketExpanded(group),true);
  f.toggleMarketSection("SE",false);assert.equal(f.marketExpanded(group),false);
  group={...group,status:"closed"};assert.equal(f.marketExpanded(group),false);
  group={...group,status:"unknown"};assert.equal(f.marketExpanded(group),true);
  f.marketMode="manual";f.marketManual.SE=false;assert.equal(f.marketExpanded(group),false);
  f.setMarketMode("auto");assert.equal(f.marketExpanded(group),true);
  f.marketPins.add("SE");group={...group,status:"closed"};assert.equal(f.marketExpanded(group),true);
  f.marketPins.clear();f.marketMode="all";assert.equal(f.marketExpanded(group),true);
}

// Swedish 1D strategy signal is distinct from US intraday and crypto.
{
  const f=new Card(),id="sensor.swed_daily";
  const now=Date.now(),format=new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Stockholm",year:"numeric",month:"2-digit",day:"2-digit"});
  let localClose=f.previousSwedishDailySession(now)||format.format(now-86400000);for(let i=2;[0,6].includes(new Date(localClose).getUTCDay());i++)localClose=format.format(now-i*86400000);
  const d={model_version:"swedish-daily-1.0.0",instrument_id:"equity:XSTO:SWED-A",source:"easy_stock",currency:"SEK",timeframe:"1D close",watch_only:true,simulation_only:true,championship_eligible:false,status:"ready",observations:60,required_observations:50,sample_coverage:1,unobserved_weekdays:0,max_consecutive_unobserved_weekdays:0,signal_at:localClose,computed_at:new Date(now-1000).toISOString(),signals:["combined","rsi","macd","momentum","trend"].map(strategy=>({strategy,action:"buy",reason:"test"}))};
  f.config={entities:[id]};
  const a={instrument_id:d.instrument_id,market_id:"SE",source:"easy_stock",international_equity:true,equity_mode:"international_daily",symbol:"SWED-A",unit_of_measurement:"SEK",provider_status:"ok",daily_signal_analysis:d,daily_analysis:{status:"ready",currency:"SEK",observations:60,required_observations:50,indicators:{rsi14:55,return_5_sessions_pct:3}}};
  f._hass={states:{[id]:state(id,120,a)}};
  assert.match(f.signalBadge(id),/BUY · 1D/);
  assert.match(f.signalCenter(),/Stocks · Sweden · 1D/);
  assert.match(f.signalCenter(),/outside Championship/);
  assert.match(f.technical(id),/Simulated daily signals/);
  assert.match(f.technical(id),/Momentum \(5 observed sessions\)/);
  assert.equal(f.displayAnalysisFor(id,now+46*60000).status,"stale");
  d.signals[0].action="sell";
  assert.match(f.signalBadge(id),/SELL · 1D/);
  d.status="warming_up";assert.match(f.signalBadge(id),/WARMING UP/);assert.doesNotMatch(f.technical(id),/>SELL</);
  d.status="ready";d.sample_coverage=.5;assert.match(f.signalBadge(id),/DATA GAPS/);
  d.sample_coverage=1;d.championship_eligible=true;assert.doesNotMatch(f.signalBadge(id),/SELL/);
  d.championship_eligible=false;a.provider_status="invalid_source";assert.doesNotMatch(f.signalBadge(id),/SELL/);
  a.provider_status="ok";d.signal_at=new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Stockholm",year:"numeric",month:"2-digit",day:"2-digit"}).format(now);assert.match(f.signalBadge(id),/STALE/);
}
console.log("Swedish daily strategy regressions passed");

// b28: common committed endpoints, gap-aware observed drawdown and daily risk.
{
  const f=new Card(),ids=["combined","rsi","macd","momentum","trend","buy_hold","random","cash_only"];
  const start=Date.parse("2026-12-01T00:00:00Z");
  const points=Array.from({length:15*96+1},(_,i)=>({at:new Date(start+i*900000).toISOString(),
    equity:ids.map((_,j)=>String(j===7?10000:10000+(j+1)*i/10+((Math.floor(i/96)%2)*50)))}));
  const data={strategy_ids:ids,points,point_count:points.length,period:"season",last_committed_at:points.at(-1).at};
  const c=f.championshipComparison(data),row=c.rows[0],bh=c.rows[5],cash=c.rows[7];
  assert.equal(c.count,15);assert.equal(c.possible,15);assert.equal(c.ready,true);
  assert.ok(Math.abs(row.returnPct-(points.at(-1).equity[0]/10000-1)*100)<1e-10);
  assert.ok(Math.abs(row.vsBuyHold-(row.returnPct-bh.returnPct))<1e-10);
  assert.equal(row.vsCash,row.returnPct);assert.equal(cash.returnPct,0);assert.equal(cash.volatility,0);assert.equal(cash.sharpe,null);
  assert.ok(Number.isFinite(row.sharpe));assert.ok(Number.isFinite(row.vsSharpe));
  // Independent calculation on the actual daily pairs.
  const ret=Array.from({length:15},(_,i)=>(Number(points[(i+1)*96].equity[0])/Number(points[i*96].equity[0])-1)*100);
  const avg=ret.reduce((a,b)=>a+b)/ret.length,sd=Math.sqrt(ret.reduce((a,b)=>a+(b-avg)**2,0)/(ret.length-1));
  assert.ok(Math.abs(row.sharpe-avg/sd*Math.sqrt(365))<1e-10);
  points[96].equity[0]=null;
  const g=f.championshipComparison(data);assert.equal(g.count,13);assert.equal(g.ready,false);
  assert.equal(g.rows[0].drawdownPartial,true);assert.equal(g.rows[0].sharpe,null);assert.equal(g.rows[5].sharpe,null);
  assert.equal(g.rows[0].returnPct,row.returnPct);
  points.at(-1).equity[5]=null;
  const b=f.championshipComparison(data);assert.equal(b.rows[0].vsBuyHold,null);assert.equal(b.rows[5].returnPct,null);
  const short=f.championshipComparison({strategy_ids:ids,points:points.slice(0,1)});
  assert.equal(short.rows[0].returnPct,null);assert.equal(short.rows[0].drawdown,null);
  const dip=f.championshipComparison({strategy_ids:ids,points:[100,120,null,90,110].map(v=>({equity:ids.map(()=>v===null?null:String(v))}))});
  assert.equal(dip.rows[0].drawdown,25);assert.equal(dip.rows[0].drawdownPartial,true);
  assert.ok(Math.abs(dip.rows[0].returnPct-10)<1e-10);
  const empty=f.championshipComparison({strategy_ids:ids,points:[]});assert.equal(empty.rows[0].returnPct,null);
  f.curveIdentity=()=>"test";f.curveKey="test";f.curveData=data;
  assert.match(f.championshipComparisonPanel(),/STRATEGY COMPARISON/);
  assert.match(f.championshipComparisonPanel(),/Risk metrics unavailable/);
  assert.match(f.championshipComparisonPanel(),/Buy &amp; Hold/);
  f.curveKey="other";assert.equal(f.championshipComparisonPanel(),"");
}
{
  const f=new Card(),id="sensor.source_stamp",now=Date.parse("2026-12-21T11:00:00Z");
  const a={symbol:"TEST",source:"coingecko",observed_at:"2026-12-21T10:45:00Z",received_at:"2026-12-21T10:50:00Z"};
  f._hass={config:{time_zone:"Europe/Stockholm"},states:{[id]:state(id,100,a)}};
  assert.equal(f.sourceTimes(id,now).stamp,a.observed_at);
  assert.match(f.sourceTimeLabel(id,now),/11:45/);
  assert.match(f.sourceTimeTitle(id,now),/Mottagen av MarketInsights:.*11:50/);
  a.source="easy_stock";a.timestamp_kind="ha_state_update";a.source_state_updated_at="2026-12-21T10:42:00Z";
  assert.equal(f.sourceTimes(id,now).stamp,a.source_state_updated_at);
  assert.match(f.sourceTimeBadge(id,now),/Källa HA:.*11:42/);
  delete a.source_state_updated_at;
  assert.equal(f.sourceTimes(id,now).stamp,null);
  assert.equal(f.sourceTimeLabel(id,now),"Källa HA: —");
  a.source_state_updated_at="2026-12-21T10:55:00Z";assert.equal(f.sourceTimes(id,now).stamp,null);
  a.source_state_updated_at="2026-12-21T11:05:00Z";assert.equal(f.sourceTimes(id,now).stamp,null);
}
console.log("Championship comparison and source timestamp regressions passed");
{
 const f=new Card(),now=Date.parse("2026-12-21T11:00:00Z");
 const a="sensor.group_a",b="sensor.group_b";
 f.config={entities:[a,b]};
 f._hass={config:{time_zone:"Europe/Stockholm"},states:{
 [a]:state(a,100,{symbol:"AAA",source:"coingecko",observed_at:"2026-12-21T10:00:00Z",received_at:"2026-12-21T10:02:00Z",unit_of_measurement:"SEK"}),
 [b]:state(b,100,{symbol:"BBB",source:"coingecko",observed_at:"2026-12-21T10:30:00Z",received_at:"2026-12-21T10:32:00Z",unit_of_measurement:"SEK"})}};
 const html=f.sourceGroupStamp([a,b],now);
 assert.match(html,/11:00.*11:30/);assert.match(html,/Mottagen av MarketInsights/);
 delete f._hass.states[b].attributes.observed_at;
 assert.match(f.sourceGroupStamp([a,b],now),/saknas 1\/2/);
 assert.doesNotMatch(f.tiles([a],null,now),/asset-source/);
}
console.log("Group source timestamp regressions passed");
{
 const f=new Card(),now=Date.parse("2026-12-21T11:00:00Z");
 const a="sensor.group_a",b="sensor.group_b";
 f.config={entities:[a,b]};
 f._hass={config:{time_zone:"Europe/Stockholm"},states:{
 [a]:state(a,100,{symbol:"AAA",source:"coingecko",observed_at:"2026-12-21T10:00:00Z",received_at:"2026-12-21T10:02:00Z",unit_of_measurement:"SEK"}),
 [b]:state(b,100,{symbol:"BBB",source:"coingecko",observed_at:"2026-12-21T10:30:00Z",received_at:"2026-12-21T10:32:00Z",unit_of_measurement:"SEK"})}};
 const summary=f.sourceChipSummary([a,b],now);
 assert.match(summary.label,/11:00.*11:30/);assert.match(summary.detail,/Mottagen av MarketInsights/);
 delete f._hass.states[b].attributes.observed_at;
 assert.match(f.sourceChipSummary([a,b],now).label,/saknas 1/);
 assert.doesNotMatch(f.tiles([a],null,now),/asset-source/);
}
console.log("Top status chip timestamps passed");
{
 const f=new Card(),id="sensor.status_test";
 f.config={entities:[id]};
 f._hass={states:{[id]:state(id,100,{coin_id:"bitcoin",symbol:"BTC",source:"coingecko",observed_at:"2026-12-21T10:00:00Z",received_at:"2026-12-21T10:01:00Z",unit_of_measurement:"SEK"})}};
 f.preseason=()=>null;
 assert.match(f.overview(),/data-status-detail="Crypto"/);
 assert.doesNotMatch(f.overview(),/data-status-detail="Crypto"[^>]*data-tab/);
 f.statusDetail="Crypto";
 assert.match(f.overview(),/aria-expanded="true"/);
 assert.match(f.overview(),/Mottagen av MarketInsights/);
 assert.match(f.overview(),/data-status-close/);
 assert.match(f.overview(),/data-status-navigate="Crypto"/);
}
console.log("Accessible compact source status regressions passed");
{
 const f=new Card();
 f.config={entities:[]};f._hass={states:{}};
 f.preseason=()=>null;f.statusDetail="Crypto";
 assert.match(f.overview(),/status-details/);
 assert.match(f.overview(),/data-status-close/);
 const source=fs.readFileSync("custom_components/market_insights/www/market-insights-card.js","utf8");
 assert.match(source,/\.status-details\{position:absolute;z-index:20;top:calc\(100% \+ 6px\)/);
 assert.match(source,/max-height:min\(65vh,480px\);overflow-y:auto/);
}
console.log("Compact status overlay regression passed");
(async()=>{
 const f=new Card();f.render=()=>{};f.tab="Championship";f.champPeriod="season";f.champStrategy="buy_hold";
 let asOf="2026-12-21T20:45:00+00:00",calls=[];
 f.preseason=()=>({state:"active",attributes:{mode:"persistent_preseason",run_id:"run",as_of:asOf}});
 const trade={strategy:"buy_hold",execution:{status:"filled",executed_at:"2026-12-06T13:21:00Z",instrument:"crypto:bitcoin",action:"buy",quantity:"0.00413320",execution_price:"483399.917",gross:"1997.99",fee:"2.00",cash_delta:"-1999.99"}};
 f._hass={states:{},callApi:async(method,url)=>{calls.push(url);const n=calls.length;return {schema:1,source:"committed_simulated_fills",simulation_only:true,official:false,strategy:"buy_hold",period:"season",run_id:"run",report_as_of:asOf,trades:n===3?[trade]:[],next_before:n<3?"2026-12-10T00:00:00+00:00":null};}};
 await f.loadChampTrades();
 assert.equal(calls.length,3);assert.equal(f.tradePages.length,3);assert.equal(f.tradeCursor,null);
 const html=f.champTrades();assert.match(html,/SIMULERADE TRANSAKTIONER/);assert.match(html,/BITCOIN/);assert.match(html,/BUY/);assert.match(html,/Avgift SEK/);assert.doesNotMatch(html,/Inga genomförda/);
 asOf="2026-12-21T21:00:00+00:00";assert.match(f.champTrades(),/Ladda transaktioner/);assert.doesNotMatch(f.champTrades(),/BITCOIN/);
 f._hass.callApi=async()=>{throw Error("409")};await f.loadChampTrades();assert.match(f.champTrades(),/Kunde inte läsa/);
 f._hass.callApi=async()=>({schema:1,source:"committed_simulated_fills",simulation_only:true,official:false,strategy:"buy_hold",period:"season",run_id:"run",report_as_of:asOf,trades:[],next_before:null});await f.loadChampTrades();assert.match(f.champTrades(),/Inga genomförda transaktioner/);
 console.log("Championship transaction UI regressions passed");
})().catch(err=>{console.error(err);process.exitCode=1;});

// Planned schedule is independent of quote/provider status, handles holidays,
// DST, shortened days, lunch breaks and its finite coverage.
{
 const t=new Card();t._hass={config:{time_zone:'Europe/Stockholm'},states:{}};
 const at=s=>Date.parse(s);
 assert.match(t.calendarLabel('SE',at('2026-12-24T08:00:00Z')),/öppnar mån 28 dec\./);
 assert.match(t.calendarLabel('SE',at('2027-04-30T09:00:00Z')),/stänger fre 30 apr\. 13:00/);
 assert.match(t.calendarLabel('US',at('2027-03-15T13:00:00Z')),/öppnar mån 15 mars 14:30/);
 assert.match(t.calendarLabel('JP',at('2026-12-24T02:45:00Z')),/paus · öppnar tors 24 dec\. 04:30/);
 assert.equal(t.calendarLabel('SE',at('2028-01-02T00:00:00Z')),'Kalender saknas');
 assert.equal(t.calendarLabel('CRYPTO',at('2026-12-24T08:00:00Z')),'');
}

(async()=>{
  // Crypto mini charts use the same local series as the expanded chart.
  // A single bad/short series falls back independently; observed gaps survive.
  const f=new Card();f.render=()=>{};f.historyCurrency="USD";
  const ids=["sensor.test_btc","sensor.test_xrp","sensor.test_ada"];
  const coins=["bitcoin","ripple","cardano"], now=Date.now();
  f.config={entities:ids};
  const mk=(id,coin)=>state(id,100,{instrument_id:"crypto:"+coin,coin_id:coin,symbol:coin,source:"coingecko",unit_of_measurement:"SEK",price_usd:10,interval_minutes:15,received_at:new Date(now).toISOString()});
  const states=Object.fromEntries(ids.map((id,i)=>[id,mk(id,coins[i])]));
  const iso=t=>new Date(t).toISOString();
  let localCalls=[],recorderCalls=[];
  f._hass={states,callApi:async(method,url)=>{
    if(url.startsWith("market_insights/local_history?")){
      const params=new URLSearchParams(url.split("?")[1]),instrument=params.get("instrument_id");
      localCalls.push(instrument);assert.equal(params.get("currency"),"USD");assert.equal(params.get("hours"),"24");
      if(instrument==="crypto:cardano")throw Error("cache unavailable");
      const points=(instrument==="crypto:ripple"?[now-7200000]:[now-3600000,now-2700000,now-600000]).map((t,i)=>({t:iso(t),received_at:iso(t+1000),v:10+i}));
      return {schema:1,storage:"chart_currency",instrument_id:instrument,currency:"USD",source:"coingecko",hours:24,resolution:"observed",start:iso(now-86400000),end:iso(now),first_observed_at:points[0].t,last_observed_at:points.at(-1).t,sample_count:points.length,point_count:points.length,points};
    }
    recorderCalls.push(url);
    return ids.slice(1).map((id,i)=>[0,1].map(n=>({entity_id:id,state:"100",attributes:{price_usd:20+i+n,observed_at:iso(now-1800000+n*900000)}})));
  }};
  await f.loadTrends();
  assert.equal(localCalls.length,3);assert.equal(recorderCalls.length,1);
  assert.equal(f.sparkSources[ids[0]],"MarketInsights SQLite");
  assert.equal(f.sparkSources[ids[1]],"HA Recorder");assert.equal(f.sparkSources[ids[2]],"HA Recorder");
  assert.equal(f.sparkPoints[ids[0]].length,3);assert.equal(f.sparkPoints[ids[1]][0].v,20);
  assert.equal((f.sparkline(ids[0]).match(/<polyline/g)||[]).length,1);
  assert.equal((f.sparkline(ids[0]).match(/<circle/g)||[]).length,1);
  assert.match(f.sparkline(ids[0]),/MarketInsights SQLite/);
  assert.ok(!decodeURIComponent(recorderCalls[0]).includes(ids[0]));
  // Failure of the Recorder must not remove successful local data.
  f.trendKey="";f._hass.callApi=async(method,url)=>{if(url.startsWith("history/"))throw Error("offline");if(url.includes("bitcoin")){const points=[now-1800000,now-900000].map((t,i)=>({t:iso(t),received_at:iso(t+1000),v:10+i}));return {schema:1,storage:"chart_currency",instrument_id:"crypto:bitcoin",currency:"USD",source:"coingecko",hours:24,resolution:"observed",start:iso(now-86400000),end:iso(now),first_observed_at:points[0].t,last_observed_at:points[1].t,sample_count:2,point_count:2,points};}throw Error("offline");};
  await f.loadTrends();assert.equal(f.sparkPoints[ids[0]].length,2);assert.equal(f.sparkSources[ids[0]],"MarketInsights SQLite");
  console.log("Crypto local mini chart regressions passed");
})().catch(err=>{console.error(err);process.exitCode=1;});

(async()=>{
  const f=new Card(),id="sensor.marker_btc",stock="sensor.marker_stock",season="sensor.marketinsights_preseason",now=Date.now();
  const iso=t=>new Date(t).toISOString();f.render=()=>{};f.historyCurrency="USD";f.config={entities:[id,stock]};
  f._hass={states:{
    [id]:state(id,100,{instrument_id:"crypto:bitcoin",coin_id:"bitcoin",symbol:"BTC",source:"coingecko",unit_of_measurement:"USD"}),
    [stock]:state(stock,100,{instrument_id:"equity:XNAS:AAPL",source:"twelve_data",unit_of_measurement:"USD"}),
    [season]:state(season,"active",{})}};
  const points=[{t:now-3600000,v:100},{t:now-2700000,v:102},{t:now-1800000,v:101},{t:now-900000,v:103},{t:now,v:104}];
  const row=(t,action,valid=true)=>({entity_id:season,state:"active",last_updated:iso(t),attributes:{analysis:{"crypto:bitcoin":{status:valid?"ready":"stale",signal_at:iso(t-60000),signals:[{strategy:"combined",action}]}}}});
  const rows=[row(now-3600000,"hold"),row(now-2700000,"buy"),row(now-1800000,"hold"),row(now-900000,"sell")];
  const stockrow=(t,action)=>({entity_id:stock,state:"100",last_updated:iso(t),attributes:{technical_analysis:{status:"ready",signal_at:iso(t-60000),signals:[{strategy:"combined",action}]}}});
  let calls=0;f._hass.callApi=async(method,url)=>{calls++;assert.ok(url.startsWith("history/period/"));return [rows,[stockrow(now-3600000,"hold"),stockrow(now-2700000,"buy")]];};
  const signals=await f.loadSparkSignals([id,stock],{[id]:points,[stock]:points},new Date(now));
  assert.equal(calls,1);assert.equal(signals[id].map(x=>x.action).join(","),"buy,sell");assert.equal(signals[stock][0].action,"buy");
  f.sparkPoints[id]=points;f.sparkSignals=signals;
  assert.match(f.sparkline(id),/spark-signal/);assert.match(f.sparkline(id),/simulerad Combined-signal/);assert.match(f.sparkline(id),/ingen affär/);
  assert.equal((f.sparkline(id).match(/<line class="spark-signal"/g)||[]).length,2);
  assert.equal((f.sparkline(id).match(/class="spark-signal-label"/g)||[]).length,2);
  f.sparkSignals[id]=[signals[id][0],{...signals[id][1],point:{t:signals[id][0].point.t+60000,v:101}}];
  assert.equal((f.sparkline(id).match(/<line class="spark-signal"/g)||[]).length,2);
  assert.equal((f.sparkline(id).match(/class="spark-signal-label"/g)||[]).length,1);
  assert.equal(f.sparkSignalEvents(id,[rows[0],row(now-2700000,"buy",false),rows[2],rows[3]],points,now).length,1);
  assert.equal(f.sparkSignalEvents(id,[rows[0],row(now-900000,"buy")],points,now).length,0);
  assert.equal(f.sparkSignalEvents(id,[rows[1]],points,now).length,0);
  // An HA signal can arrive just after the final observed quote at market close.
  const endPoints=points.slice(0,4),last=endPoints.at(-1).t;
  const stockAfter=stockrow(last+65000,"buy");
  const stockBefore=stockrow(last-900000,"hold");
  const edge=f.sparkSignalEvents(stock,[stockBefore,stockAfter],endPoints,now);
  assert.equal(edge.length,1);assert.equal(edge[0].point.t,last);
  assert.equal(f.sparkSignalEvents(stock,[stockBefore,stockrow(last+31*60000,"buy")],endPoints,last+32*60000).length,0);
  assert.equal(f.sparkSignalEvents(id,[row(last-900000,"hold"),row(last+16*60000,"buy")],endPoints,last+17*60000).length,0);

  const sid="sensor.marker_se",at=Date.parse("2026-12-29T10:00:00Z"),sePoints=[{t:at-1800000,v:100},{t:at-900000,v:101},{t:at,v:102}];
  f._hass.states[sid]=state(sid,100,{instrument_id:"equity:XSTO:VOLV-B",market_id:"SE",source:"easy_stock",international_equity:true,unit_of_measurement:"SEK"});
  const seRow=(t,action,day="2026-12-28")=>({state:"100",last_updated:iso(t),attributes:{daily_signal_analysis:{model_version:"swedish-daily-1.0.0",instrument_id:"equity:XSTO:VOLV-B",source:"easy_stock",currency:"SEK",watch_only:true,simulation_only:true,championship_eligible:false,status:"ready",signal_at:day,computed_at:iso(t-1000),sample_coverage:1,max_consecutive_unobserved_weekdays:0,signals:[{strategy:"combined",action}]}}});
  assert.equal(f.sparkSignalEvents(sid,[seRow(at-1800000,"hold"),seRow(at-900000,"buy")],sePoints,at).length,1);
  assert.equal(f.sparkSignalEvents(sid,[seRow(at-1800000,"hold","2026-12-23"),seRow(at-900000,"buy","2026-12-23")],sePoints,at).length,0);
  f._hass.callApi=async()=>{throw Error("Recorder unavailable")};
  assert.equal(Object.keys(await f.loadSparkSignals([id],{[id]:points},new Date(now))).length,0);
  console.log("Observed mini-chart signal markers passed");
})().catch(err=>{console.error(err);process.exitCode=1;});
