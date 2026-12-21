/* MarketInsights Premium — 2026.12.0b32 */
const MI_VERSION = "2026.12.0b32";
const MI_DEFAULTS = ["btc","eth","sol","xrp","ada","aapl","msft","nvda","tsla","usd_sek","eur_sek"].map(s=>"sensor.marketinsights_"+s+"_price");
const MI_ESC = v => String(v ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const MI_NUM = (v, digits=2) => (Math.abs(Number(v))<.5*10**(-digits)?0:Number(v)).toLocaleString("sv-SE",{maximumFractionDigits:digits});
// Reference regular cash-equity sessions, not a verified historical calendar.
// Extended-hours, auctions, holidays and early closes are not inferred.
const MI_MINUTE=60000, MI_DAY=86400000;
const MI_REGULAR={
  US:["America/New_York",[[570,960]]],
  SE:["Europe/Stockholm",[[540,1050]]],
  DE:["Europe/Berlin",[[540,1050]]],
  JP:["Asia/Tokyo",[[540,690],[750,930]]],
  GB:["Europe/London",[[480,990]]],
  HK:["Asia/Hong_Kong",[[570,720],[780,960]]]
};
class MarketInsightsCard extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this.period=24;this.external=false;this.chartTimePreference="trading";this.historyResolution="observed";try{if(localStorage.getItem("marketinsights.chartTime")==="calendar")this.chartTimePreference="calendar";}catch(e){}this.historyCurrency="SEK";try{this.historyCurrency=localStorage.getItem("marketinsights.currency")==="USD"?"USD":"SEK";}catch(e){}this.hiddenOverview=new Set();try{this.hiddenOverview=new Set(JSON.parse(localStorage.getItem("marketinsights.hiddenOverview")||"[]"));}catch(e){}this.customStart="";this.customEnd="";this.historySource="HA Recorder";this.tab="Overview";this.champPeriod="season";this.champStrategy=null;this.tradePages=[];this.tradeKey="";this.tradeCursor=null;this.tradeLoading=false;this.tradeError="";this.tradeRequest=0;this.curveData=null;this.curveKey="";this.curveRequest=0;this.curveLoading=false;this.curveError="";this.curveHidden=new Set();this.selected=null;this.history=[];this.request=0;this.historyKey="";this.error="";this.loading=false;this.open=new Set();this.chartPanel=null;this.detailOpen=false;this.sparkPoints={};this.tickerPaused=false;this.fxPrefs={};try{this.fxPrefs=JSON.parse(localStorage.getItem("marketinsights.fxPrefs")||"{}")||{};}catch(e){}this.indexPrefs={};try{this.indexPrefs=JSON.parse(localStorage.getItem("marketinsights.indexPrefs")||"{}")||{};}catch(e){}this.discovery=null;this.discoveryType="crypto";this.discoveryReadAt=0;this.discoveryBusy=false;this.discoveryError="";this.discoverySort="score";this.watchQuery="";this.watchType="crypto";try{const saved=localStorage.getItem("marketinsights.watchType");if(["stock","swedish"].includes(saved))this.watchType=saved;}catch(e){}this.stockRows=[];this.swedishRows=[];this.swedishLimit=null;this.internationalEnabled=false;this.watchResults=[];this.watchRows=[];this.watchCore=[];this.watchLimit=null;this.twelveLimit=null;this.twelveCount=null;this.watchReady=false;this.watchSearched=null;this.watchNotice="";this.watchError="";this.watchBusy=false;this.watchOperation="";this.lab=null;this.labBusy=false;this.labError="";this.labReports=[];this.labResult=null;this.labStrategy="combined";this.trends={};this.trendSpans={};this.trendKey="";this.trendRequest=0; this.marketMode="auto";this.marketPins=new Set();this.marketManual={};this.stockFocusMode="focus";this.stockFocusOrder={};this.stockFocusHighlights=new Set();try{if(localStorage.getItem("marketinsights.stockFocus")==="original")this.stockFocusMode="original";}catch(e){}try{const p=JSON.parse(localStorage.getItem("marketinsights.marketFocus")||"{}");if(["auto","manual","all"].includes(p.mode))this.marketMode=p.mode;this.marketPins=new Set(Array.isArray(p.pins)?p.pins.filter(x=>typeof x==="string"):[]);this.marketManual=Object.fromEntries(Object.entries(p.manual||{}).filter(([k,v])=>typeof v==="boolean"));}catch(e){} }
  connectedCallback(){
    // HA may not emit another MarketInsights state update when a source goes
    // quiet. Refresh presentation on an evidence transition, without polling.
    if(this.sessionTimer==null)this.sessionTimer=setInterval(()=>this.refreshSessionStatus(),60000);
  }
  disconnectedCallback(){if(this.sessionTimer!=null){clearInterval(this.sessionTimer);this.sessionTimer=null;}}
  sessionSignature(now=Date.now()){
    return JSON.stringify(this.entities().map(id=>{const x=this.sessionInfo(id,now),d=this.displayAnalysisFor(id,now);return [id,x.state,x.stale===true,x.unavailable===true,d?.status,d?.awaiting_refresh===true];}));
  }
  refreshSessionStatus(now=Date.now()){
    if(!this.config||!this._hass||!["Overview","Crypto","Stocks","Indices","Commodities","Signals"].includes(this.tab))return;
    if(this.sessionSignature(now)!==this.lastSessionSignature)this.render();
  }
  setConfig(config){this.config={...config};this.historyKey="";this.trendKey="";this.trendRequest++;this.trends={};this.selected=null;this.render();}
  set hass(hass){const previous=this._hass;this._hass=hass;if(!this.config)return;if(this.tab==="Championship")this.loadChampCurve();if(this.tab==="Discovery"&&!this.discoveryBusy&&Date.now()-this.discoveryReadAt>=60000)this.loadDiscovery();if(previous&&this.renderSignature(previous)===this.renderSignature(hass))return;if(this.shadowRoot.activeElement?.matches?.("[data-watch-query],[data-lab]"))return;const entities=this.visibleEntities();if(!this.selectionAllowed(this.selected,entities)){this.selected=entities[0]||null;if(!this.coinId(this.selected))this.external=false;this.history=[];this.historyKey="";this.request++;if(this.external&&this.detailOpen)this.loadHistory(true);}this.render();if(this.detailOpen)this.loadHistory();this.loadTrends();}
  renderSignature(hass){return JSON.stringify(Object.entries(hass.states).filter(([id,s])=>id.startsWith("sensor.marketinsights_")||id.startsWith("sensor.market_insights_")||s.attributes?.instrument_id?.startsWith("commodity:")||s.attributes?.instrument_id?.startsWith("index:")||s.attributes?.international_equity===true||s.attributes?.watch_only===true||(this.config?.entities||[]).some(e=>(typeof e==="string"?e:e.entity)===id)||id===this.config?.diagnostic_entity).map(([id,s])=>[id,s.state,s.last_updated]));}
  getCardSize(){return 7;}
  getGridOptions(){return {columns:12,min_columns:6,rows:"auto"};}
  static getStubConfig(){return {type:"custom:market-insights-card"};}
  entities(){
    if(!this._hass)return [];
    const states=this._hass.states,diag=states[this.config?.diagnostic_entity||"sensor.marketinsights_crypto_last_collection"]?.attributes||{},active=diag.active_coins;
    const explicit=this.config?.entities;
    const defaults=Array.isArray(explicit)?explicit.map(e=>typeof e==="string"?e:e.entity):[...MI_DEFAULTS,...Object.keys(states).filter(e=>/^sensor\.market_?insights_.*_price$/.test(e)&&states[e].attributes?.instrument_id)];
    const watches=Object.keys(states).filter(e=>e.startsWith("sensor.")&&states[e].attributes?.watch_only===true&&(typeof states[e].attributes?.coin_id==="string"||states[e].attributes?.instrument_id?.startsWith("equity:")));
    const indices=Object.keys(states).filter(e=>e.startsWith("sensor.")&&(["index:","commodity:"].some(prefix=>states[e].attributes?.instrument_id?.startsWith(prefix))||states[e].attributes?.international_equity===true));
    return [...new Set([...defaults,...watches,...indices])].filter(e=>states[e]&&(!Array.isArray(active)||!this.coinId(e)||active.includes(this.coinId(e)))&&(!states[e].attributes?.watch_only||!states[e].attributes?.instrument_id?.startsWith("equity:")||!Array.isArray(diag.active_stocks)||diag.active_stocks.includes(states[e].attributes.symbol)));
  }
  category(id){
    if(this._hass?.states[id]?.attributes?.instrument_id?.startsWith("commodity:"))return "Commodities";
    if(this._hass?.states[id]?.attributes?.instrument_id?.startsWith("fx:"))return "Forex";
    if(this._hass?.states[id]?.attributes?.instrument_id?.startsWith("index:"))return "Indices";
    if(this._hass?.states[id]?.attributes?.instrument_id?.startsWith("equity:"))return "Stocks";
    const symbol=this.label(id).toUpperCase();
    if(this._hass?.states[id]?.attributes.coin_id||["BTC","ETH","SOL","XRP","ADA"].includes(symbol))return "Crypto";
    if(["USD/SEK","EUR/SEK","EUR/USD","USD_SEK","EUR_SEK","EUR_USD"].includes(symbol))return "Forex";
    if(["AAPL","MSFT","NVDA","TSLA"].includes(symbol))return "Stocks";
    return "Other";
  }
  selectionAllowed(id,es=this.visibleEntities()){return es.includes(id)||(this.tab==="Overview"&&this.detailOpen&&this.entities().includes(id)&&this.category(id)==="Forex");}
  visibleEntities(){
    const all=this.entities();
    if(this.tab==="Overview")return all.filter(id=>!["Forex","Indices","Commodities"].includes(this.category(id))&&!this.hiddenOverview.has(this.coinId(id)||this._hass?.states[id]?.attributes?.instrument_id||id));
    return ["Crypto","Stocks","Forex","Indices","Commodities"].includes(this.tab)?all.filter(id=>this.category(id)===this.tab):all;
  }
  switchTab(tab){
    this.tab=tab==="Forex"?"Overview":tab;this.detailOpen=false;this.chartPanel=null;
    if(tab==="Championship")this.loadChampCurve();
    if(tab==="Watchlist")this.loadWatchlist();
    if(tab==="Discovery")this.loadDiscovery();
    if(tab==="Backtesting"){this.initLab();this.refreshLabReports();}
    const es=this.visibleEntities();
    if(!es.includes(this.selected))this.selected=es[0]||null;if(!this.coinId(this.selected))this.external=false;this.history=[];this.historyKey="";this.request++;
    this.render();
  }
  localTime(value){
    const t=Date.parse(value);if(!Number.isFinite(t))return "—";
    try{return new Intl.DateTimeFormat("sv-SE",{timeZone:this._hass?.config?.time_zone||"Europe/Stockholm",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23",timeZoneName:"short"}).format(t);}catch(e){return new Date(t).toISOString();}
  }
  quoteAge(id){
    const a=this._hass?.states[id]?.attributes||{},ms=Date.parse(a.received_at)-Date.parse(a.observed_at);
    return Number.isFinite(ms)&&ms>=0?MI_NUM(ms/1000,1)+" sek":"—";
  }
  displayUnit(id){const native=this.unit(id),category=this.category(id),attrs=this._hass?.states[id]?.attributes||{};if(attrs.international_equity===true||!["Crypto","Stocks"].includes(category))return native;if(category==="Stocks"&&this.historyCurrency==="SEK"&&native==="USD"&&!(typeof attrs.price_sek==="number"&&Number.isFinite(attrs.price_sek)&&attrs.price_sek>0))return native;return this.historyCurrency;}
  displayValue(id){if(this.number(id)===null)return null;return this.currencyValue(id,this._hass.states[id]);}
  currencyValue(id,state){
    if(!state||["unknown","unavailable",""].includes(state.state))return null;
    const unit=this.displayUnit(id),native=this.unit(id);
    const v=unit===native?Number(state.state):state.attributes?.[unit==="USD"?"price_usd":"price_sek"];
    return typeof v==="number"&&Number.isFinite(v)&&v>0?v:null;
  }
  historyPoints(id,rows){
    const points=new Map();
    for(const s of rows){const t=Date.parse(s.attributes?.observed_at||s.attributes?.source_state_updated_at||s.last_updated||s.last_changed),v=this.currencyValue(id,s);if((s.attributes?.international_equity===true||["Indices","Commodities"].includes(this.category(id)))&&!s.attributes?.observed_at&&s.attributes?.market_state!=="REGULAR"&&s.attributes?.price_is_live!==true)continue;if(Number.isFinite(t)&&v!==null&&!points.has(t))points.set(t,{t,v,marketOpen:s.attributes?.international_equity===true?s.attributes?.market_session_state==="open":s.attributes?.market_open});}
    return [...points.values()].sort((a,b)=>a.t-b.t);
  }
  setCurrency(value){
    if(!["SEK","USD"].includes(value)||value===this.historyCurrency)return;
    this.historyCurrency=value;try{localStorage.setItem("marketinsights.currency",value);}catch(e){}
    this.request++;this.trendRequest++;this.history=[];this.historyKey="";this.trendKey="";this.trends={};this.sparkPoints={};this.trendSpans={};this.render();
    if(this.detailOpen)this.loadHistory(true);this.loadTrends();
  }
  currencyButtons(){return '<div class="currency-switch">'+["SEK","USD"].map(c=>'<button data-currency="'+c+'" aria-pressed="'+(c===this.historyCurrency)+'" class="'+(c===this.historyCurrency?"active":"")+'">'+c+'</button>').join("")+'</div>';}
  usdPrice(id){
    if(["Forex","Indices"].includes(this.category(id)))return "";const attrs=this._hass?.states[id]?.attributes||{},secondary=this.displayUnit(id)==="USD"?"SEK":"USD",value=secondary===this.unit(id)?this.number(id):secondary==="SEK"?attrs.price_sek:attrs.price_usd;
    return this.number(id)!==null&&typeof value==="number"&&Number.isFinite(value)&&value>0?"<small class=\"usd\">"+MI_NUM(value,value<1?6:2)+" "+secondary+"</small>":"";
  }
  priceText(id,value){return this.category(id)==="Forex"?Number(value).toLocaleString("sv-SE",{minimumFractionDigits:4,maximumFractionDigits:5}):MI_NUM(value,value<1?6:2);}
  number(id){const s=this._hass?.states[id]?.state;return s!==undefined&&s!==""&&Number.isFinite(Number(s))?Number(s):null;}
  label(id){return this._hass?.states[id]?.attributes.commodity_name||this._hass?.states[id]?.attributes.index_name||this._hass?.states[id]?.attributes.symbol||(this._hass?.states[id]?.attributes.friendly_name||id||"").replace(/^MarketInsights\s*/i,"").replace(/\sprice$/i,"");}
  unit(id){return this._hass?.states[id]?.attributes.unit_of_measurement||"";}
  coinId(id){if(this._hass?.states[id]?.attributes?.instrument_id?.startsWith("equity:"))return undefined;return this._hass?.states[id]?.attributes.coin_id||({BTC:"bitcoin",ETH:"ethereum",SOL:"solana",XRP:"ripple",ADA:"cardano"})[this.label(id).toUpperCase()];}
  historyUnit(){return this.displayUnit(this.selected);}
  async externalHistory(){
    const id=this.selected,coin=this.coinId(id);if(!coin)return;
    const end=this.customEnd?new Date(this.customEnd+"T00:00:00Z"):new Date();
    const start=this.customStart?new Date(this.customStart+"T00:00:00Z"):new Date(end.getTime()-Math.min(this.period,364*24)*3600000);
    const request=++this.request;this.loading=true;this.error="";this.history=[];this.historyCoverage=null;this.historyResolution="observed";this.historySource="CoinGecko";
    this.render();
    try{
      if(!Number.isFinite(+start)||!Number.isFinite(+end)||start>=end)throw Error("Ogiltigt datumintervall");
      const interval=end-start<=100*86400000?"hourly":"daily";
      const query=new URLSearchParams({coin,currency:this.historyCurrency,start:start.toISOString(),end:end.toISOString(),interval});
      const result=await this._hass.callApi("GET","market_insights/history?"+query.toString());
      if(request!==this.request)return;
      this.history=(result.points||[]).map(p=>({t:Date.parse(p.t),v:Number(p.v)})).filter(p=>Number.isFinite(p.t)&&Number.isFinite(p.v)&&p.v>0).sort((a,b)=>a.t-b.t);
      this.historyResolution=result.requested_interval==="daily"?"provider_daily":result.requested_interval==="hourly"?"provider_hourly":"observed";
      this.historySource="CoinGecko · requested "+result.requested_interval;
    }catch(e){if(request!==this.request)return;this.error="Historik kunde inte hämtas. Kontrollera datum (max 365 dagar) och API-budget.";}
    finally{if(request===this.request){this.loading=false;this.render();}}
  }
  ledgerSeries(id){
    const attrs=this._hass?.states[id]?.attributes||{},instrument=attrs.instrument_id,currency=this.displayUnit(id);
    if(typeof instrument!=="string"||attrs.international_equity===true)return null;
    if(instrument.startsWith("crypto:")&&["SEK","USD"].includes(currency)&&(!attrs.source||attrs.source==="coingecko"))return {instrument,currency,source:"coingecko",storage:currency==="USD"?"chart_currency":"quote_ledger"};
    if((instrument.startsWith("equity:XNAS:")||instrument.startsWith("fx:"))&&(!attrs.source||attrs.source==="twelve_data")){
      if(currency===this.unit(id))return {instrument,currency,source:"twelve_data",storage:"quote_ledger"};
      if(instrument.startsWith("equity:XNAS:")&&currency==="SEK"&&this.unit(id)==="USD")return {instrument,currency,source:"twelve_data",storage:"quote_ledger",converted:true};
    }
    return null;
  }
  dailySeries(id){
    const a=this._hass?.states[id]?.attributes||{},instrument=a.instrument_id,currency=this.displayUnit(id);
    if(typeof instrument!=="string")return null;
    if((a.international_equity===true&&a.source==="easy_stock"&&currency===this.unit(id))||(instrument.startsWith("index:")&&a.source==="easy_stock"&&currency==="pts")||(instrument.startsWith("equity:XNAS:")&&a.equity_mode==="hybrid"&&a.source==="twelve_data"&&currency==="USD"))return {instrument,currency};
    return null;
  }
  validateDailyHistory(data,series,hours){
    const dateStamp=d=>typeof d==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d?Date.parse(d):NaN;
    if(data?.schema!==1||data.storage!=="daily_cache"||data.source!=="easy_stock"||data.resolution!=="exchange_daily"||data.instrument_id!==series.instrument||data.currency!==series.currency||data.hours!==hours||data.adjustment_status!=="unknown"||data.identity_status!=="unverified_exchange_and_type"||!Array.isArray(data.points)||data.point_count!==data.points.length)throw Error("Unexpected daily series");
    const start=dateStamp(data.start_date),end=dateStamp(data.end_date_exclusive),c=data.coverage;
    if(!Number.isFinite(start)||!Number.isFinite(end)||end-start!==hours*3600000||c?.basis!=="reference_weekdays_not_exchange_calendar"||!Number.isSafeInteger(c.expected)||c.expected<0||c.expected>hours/24||c.observed!==data.points.length||c.observed>c.expected)throw Error("Invalid daily coverage");
    let previous=-Infinity;
    const points=data.points.map(p=>{
      const t=dateStamp(p?.date),v=p?.close,weekday=new Date(t).getUTCDay();
      if(!Number.isFinite(t)||t<start||t>=end||t<=previous||weekday===0||weekday===6||typeof v!=="number"||!Number.isFinite(v)||v<=0)throw Error("Invalid daily observation");
      previous=t;return {t,v,day:p.date};
    });
    return {points,coverage:{daily:true,expected:c.expected,count:c.observed,resolution:"exchange_daily"}};
  }
  validateLedgerHistory(data,series,hours){
    const resolution=hours>168?"last_per_utc_hour":"observed";
    if(data?.schema!==1||data.storage!==(series.storage||"quote_ledger")||data.instrument_id!==series.instrument||data.currency!==series.currency||data.source!==series.source||data.hours!==hours||data.resolution!==resolution)throw Error("Unexpected local series");
    const start=Date.parse(data.start),end=Date.parse(data.end),first=Date.parse(data.first_observed_at),last=Date.parse(data.last_observed_at);
    if(!Number.isFinite(start)||!Number.isFinite(end)||end-start!==hours*3600000||!Array.isArray(data.points)||!Number.isSafeInteger(data.sample_count)||data.sample_count<0||data.sample_count>60000||data.point_count!==data.points.length||data.sample_count<data.point_count)throw Error("Invalid local coverage");
    if(resolution==="observed"&&data.sample_count!==data.point_count)throw Error("Invalid raw sample count");
    const conv=data.conversion,cadence=data.coverage;
    if(series.converted){
      if(conv?.method!=="prior_observed_fx"||conv.native_currency!=="USD"||conv.pair!=="USD/SEK"||conv.max_age_minutes!==60||conv.matched_count!==data.sample_count||!Number.isSafeInteger(conv.input_count)||conv.input_count<conv.matched_count||conv.input_count>60000)throw Error("Invalid FX conversion");
    }else if(conv!==undefined)throw Error("Unexpected FX conversion");
    if(cadence!==undefined&&(cadence.basis!=="utc_completed_buckets_current_cadence"||!Number.isSafeInteger(cadence.expected)||cadence.expected<0||!Number.isSafeInteger(cadence.observed)||cadence.observed<0||cadence.observed>cadence.expected||cadence.observed>data.sample_count||typeof cadence.interval_minutes!=="number"||!Number.isFinite(cadence.interval_minutes)||cadence.interval_minutes<=0))throw Error("Invalid bucket coverage");
    if(!data.points.length){
      if(data.sample_count!==0||data.first_observed_at!==null||data.last_observed_at!==null)throw Error("Invalid empty history");
      return {points:[],coverage:null};
    }
    if(!Number.isFinite(first)||!Number.isFinite(last)||first<start||last>end||first>last)throw Error("Invalid local observation bounds");
    let previous=-Infinity;
    const points=data.points.map(p=>{
      const t=Date.parse(p?.t),receipt=Date.parse(p?.received_at),v=p?.v;
      if(!Number.isFinite(t)||!Number.isFinite(receipt)||t<first||t>last||receipt<t||receipt>end||t<=previous||typeof v!=="number"||!Number.isFinite(v)||v<=0)throw Error("Invalid local observation");
      if(resolution==="last_per_utc_hour"&&Math.floor(t/3600000)===Math.floor(previous/3600000))throw Error("Duplicate UTC hour");
      if(series.converted){
        const fx=Date.parse(p.fx_observed_at),fxReceipt=Date.parse(p.fx_received_at);
        if(!Number.isFinite(fx)||!Number.isFinite(fxReceipt)||fx>t||t-fx>3600000||fxReceipt<fx||fxReceipt>receipt||typeof p.native_v!=="number"||typeof p.fx_rate!=="number"||!Number.isFinite(p.native_v)||!Number.isFinite(p.fx_rate)||p.native_v<=0||p.fx_rate<=0||Math.abs(p.native_v*p.fx_rate/v-1)>1e-10||!Number.isFinite(p.native_v*p.fx_rate))throw Error("Invalid historical FX evidence");
      }
      previous=t;
      return {t,v};
    });
    if(points.at(-1).t!==last||(resolution==="observed"&&points[0].t!==first)||(resolution==="last_per_utc_hour"&&Math.floor(points[0].t/3600000)!==Math.floor(first/3600000)))throw Error("Invalid projected bounds");
    return {points,coverage:{first,last,start,end,count:data.sample_count,resolution,conversion:conv,cadence}};
  }
  historyCoverageText(){
    const c=this.historyCoverage;
    if(!c||!this.history.length)return "";
    if(c.daily)return " · "+c.count+"/"+c.expected+" referensvardagar (ej börskalender) · prisjustering okänd";
    let label=" · "+c.count+" lagrade observationer · "+this.localTime(new Date(c.first).toISOString())+" – "+this.localTime(new Date(c.last).toISOString());
    if(c.cadence)label+=" · "+c.cadence.observed+"/"+c.cadence.expected+" avslutade UTC-intervall ("+c.cadence.interval_minutes+" min, nuvarande intervall)";
    if(c.conversion)label+=" · FX-matchning "+c.conversion.matched_count+"/"+c.conversion.input_count;
    return label;
  }
  async loadHistory(force=false){
    if(this.external&&this.coinId(this.selected)){if(force)this.externalHistory();return;}
    if(!this.selected||!this._hass)return;
    const id=this.selected, unit=this.displayUnit(id), hours=this.period, stamp=this._hass.states[id]?.attributes.received_at||this._hass.states[id]?.last_updated;
    const series=this.ledgerSeries(id),daily=hours>=720?this.dailySeries(id):null,key=[id,hours,stamp,unit,daily?"daily":series?.source||"recorder"].join("|");if(!force&&key===this.historyKey)return;
    const recorderSource=(this._hass.states[id]?.attributes?.international_equity===true||["Indices","Commodities"].includes(this.category(id)))?"HA Recorder · source snapshots":"HA Recorder";
    this.historyKey=key;const request=++this.request;this.loading=true;this.error="";this.history=[];this.historyCoverage=null;this.historyResolution="observed";this.historySource=series?"MarketInsights SQLite":recorderSource;this.render();
    try{
      const dailyFallback=daily?" · dagshistorik saknas":"";
      if(daily){
        try{
          const query=new URLSearchParams({instrument_id:daily.instrument,currency:unit,hours:String(hours)});
          const result=await this._hass.callApi("GET","market_insights/daily_chart?"+query.toString());
          if(request!==this.request||unit!==this.displayUnit(id))return;
          const local=this.validateDailyHistory(result,daily,hours);
          if(local.points.length>=2){
            this.history=local.points;this.historyCoverage=local.coverage;this.historyResolution="exchange_daily";
            this.historySource="Easy Stock · dagliga priser (börsdatum; identitet ej verifierad)";
            return;
          }
        }catch(e){if(request!==this.request||unit!==this.displayUnit(id))return;}
        this.historySource=recorderSource+dailyFallback;
      }
      if(series){
        try{
          const query=new URLSearchParams({instrument_id:series.instrument,currency:unit,hours:String(hours)});
          const result=await this._hass.callApi("GET","market_insights/local_history?"+query.toString());
          if(request!==this.request||unit!==this.displayUnit(id))return;
          const local=this.validateLedgerHistory(result,series,hours);
          if(local.points.length>=2){
            this.history=local.points;this.historyCoverage=local.coverage;this.historyResolution=local.coverage.resolution;
            this.historySource="MarketInsights SQLite · "+series.source+(series.converted?" · historisk USD/SEK":series.storage==="chart_currency"?" · direkt USD-cache":"")+(hours>168?" · sista observationen per UTC-timme":"")+dailyFallback;
            return;
          }
        }catch(e){if(request!==this.request||unit!==this.displayUnit(id))return;}
        this.historySource=recorderSource+" · SQLite saknar grafunderlag"+dailyFallback;
      }
      const end=new Date(),start=new Date(end.getTime()-hours*3600000);
      const path="history/period/"+encodeURIComponent(start.toISOString())+"?filter_entity_id="+encodeURIComponent(id)+"&end_time="+encodeURIComponent(end.toISOString());
      const result=await this._hass.callApi("GET",path);
      if(request!==this.request||unit!==this.displayUnit(id))return;
      this.history=this.withinRange(this.historyPoints(id,result?.[0]||[]),+start,+end);
    }catch(e){if(request!==this.request)return;this.history=[];this.historyKey="";this.error="Historik kunde inte hämtas från HA Recorder.";}
    finally{if(request===this.request){this.loading=false;this.render();}}
  }
  dailyIndexPoints(rows,start,end){
    const points=new Map();
    for(const row of Array.isArray(rows)?rows:[]){if(!Array.isArray(row)||typeof row[0]!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(row[0])||typeof row[1]!=="number"||!Number.isFinite(row[1])||row[1]<=0)continue;const t=Date.parse(row[0]+"T00:00:00Z");if(!Number.isFinite(t)||new Date(t).toISOString().slice(0,10)!==row[0]||t<start||t>end)continue;points.set(t,{t,v:row[1],day:row[0]});}
    return [...points.values()].sort((a,b)=>a.t-b.t);
  }
  choose(id){if(id===this.selected&&this.detailOpen){this.detailOpen=false;this.chartPanel=null;this.request++;this.render();return;}this.detailOpen=true;this.selected=id;if(!this.coinId(id))this.external=false;this.history=[];this.historyKey="";this.loadHistory(true);this.render();}
  range(h){if(h===this.period)return;this.period=h;this.customStart="";this.customEnd="";this.history=[];this.historyKey="";this.loadHistory(true);this.loadTrends();this.render();}
  marketSegments(id,points){
    const category=this.category(id),limit=(["Stocks","Commodities"].includes(category)?90:45)*60000;
    if(!["Stocks","Indices","Commodities"].includes(category)||points.some(p=>p.day))return points.length?[points]:[];
    const segments=[];let segment=[];
    for(const p of points){if(segment.length&&p.t-segment.at(-1).t>limit){segments.push(segment);segment=[];}segment.push(p);}
    if(segment.length)segments.push(segment);return segments;
  }
  recentSession(id,points){
    if(!["Stocks","Indices","Commodities"].includes(this.category(id)))return points;
    const segments=this.marketSegments(id,points);
    if(!segments.length)return [];
    // Most recent observed run, including a one-point newly opened session.
    // Do not mislabel a previous session as live, or fill missing samples.
    return segments.at(-1);
  }
  withinRange(points,start,end){return points.filter(p=>p.t>=start&&p.t<=end);}
  async loadTrends(){
    const ids=this.entities(),hours=168;if(!ids.length)return;
    const key=JSON.stringify([hours,this.historyCurrency,ids.map(id=>[id,this._hass.states[id]?.attributes.received_at||this._hass.states[id]?.last_updated])]);
    if(key===this.trendKey)return;this.trendKey=key;const request=++this.trendRequest;
    const nextTrends={},nextPoints={},nextSpans={};
    try{const end=new Date(),start=new Date(end.getTime()-hours*3600000);
      // One bounded request per group; keep crypto/FX queries at 24h.
      const groups=[ids.filter(id=>!["Stocks","Indices","Commodities"].includes(this.category(id))),ids.filter(id=>["Stocks","Indices","Commodities"].includes(this.category(id)))];
      for(const group of groups){
        if(!group.length)continue;
        const from=group===groups[0]?new Date(+end-86400000):start;
        const path="history/period/"+encodeURIComponent(from.toISOString())+"?filter_entity_id="+encodeURIComponent(group.join(","))+"&end_time="+encodeURIComponent(end.toISOString());
        const result=await this._hass.callApi("GET",path);if(request!==this.trendRequest)return;
        for(const rows of result||[]){const id=rows[0]?.entity_id;if(!group.includes(id))continue;
          const observed=this.withinRange(this.historyPoints(id,rows),+from,+end);const points=this.recentSession(id,this.category(id)==="Stocks"?observed.filter(p=>p.marketOpen!==false):observed);
          if(points.length&&this.displayValue(id)!==null){nextPoints[id]=points;if(points.length>1){nextTrends[id]=(points.at(-1).v/points[0].v-1)*100;nextSpans[id]=points.at(-1).t-points[0].t;}}
        }
      }
      this.trends=nextTrends;this.sparkPoints=nextPoints;this.trendSpans=nextSpans;
    }catch(e){if(request!==this.trendRequest)return;this.trendKey="";this.trends={};this.sparkPoints={};this.trendSpans={};}finally{if(request===this.trendRequest)this.render();}
  }
  spanLabel(ms){
    if(!Number.isFinite(ms)||ms<0)return "—";
    const m=Math.floor(ms/60000),d=Math.floor(m/1440),h=Math.floor(m%1440/60);
    return (d?d+"d ":"")+(h?h+"h ":"")+(m%60)+"m";
  }
  marketGroup(id){
    const a=this._hass?.states[id]?.attributes||{},category=this.category(id);
    if(category==="Crypto")return "CRYPTO";
    if(category==="Commodities")return "COMMODITIES";
    if(category==="Forex")return "FX";
    if(["US","SE","DE","JP","GB","HK"].includes(a.market_id))return a.market_id;
    const i=a.instrument_id||"";
    if(i.startsWith("equity:XNAS:")||["AAPL","MSFT","NVDA","TSLA"].includes(this.label(id)))return "US";
    return ({"index:^OMX":"SE","index:^GDAXI":"DE","index:^N225":"JP","index:^FTSE":"GB","index:^HSI":"HK","index:^GSPC":"US","index:^NDX":"US","index:^DJI":"US","index:^VIX":"US"})[i]||"OTHER";
  }
  sessionInfo(id,now=Date.now()){
    const s=this._hass?.states[id],a=s?.attributes||{},category=this.category(id);
    const unknown=(reason,last=null,stale=false)=>({state:"unknown",label:"SESSION UNKNOWN",reason,last,stale});
    if(this.number(id)===null)return {state:"unknown",label:"UNAVAILABLE",reason:"Kurs saknas",unavailable:true};
    if(category==="Crypto")return {state:"open",label:"OPEN (24/7)",reason:"Kontinuerlig handel; inte en garanti för färsk kurs"};
    // Read one session evidence path for both the group header and the tile.
    let reported=null;
    if(a.market_session_basis==="provider_reported"){
      if(["open","closed","pre_market","post_market"].includes(a.market_session_state))reported=a.market_session_state;
    }else if(a.market_session_basis==="provider_session_bounds"){
      if(["closed_weekend","outside_reported_session"].includes(a.market_session_state))reported="outside";
    }else if(a.market_session_state===undefined){
      // Legacy sensors: use raw provider fields only when normalized evidence is absent.
      if(a.source==="twelve_data"&&typeof a.market_open==="boolean")reported=a.market_open?"open":"closed";
      else if(a.source==="easy_stock")reported=({REGULAR:"open",CLOSED:"closed",PRE:"pre_market",POST:"post_market"})[a.market_state]||null;
      else if(a.source==="yahoo_finance"&&["closed_weekend","outside_reported_session"].includes(a.session_status))reported="outside";
    }
    const labels={open:"OPEN (provider)",closed:"CLOSED (provider)",pre_market:"PRE-MARKET (provider)",post_market:"POST-MARKET (provider)",outside:"OUTSIDE (reported session)"};
    const savedState=a.market_last_reported_state;
    const saved=a.source==="easy_stock"&&a.market_last_reported_time_kind==="ha_state_update"?({REGULAR:"open",CLOSED:"closed",PRE:"pre_market",POST:"post_market"})[savedState]:null;
    const sourceAt=saved?a.market_last_reported_source_at:a.source_state_updated_at;
    const sourceMs=Date.parse(sourceAt||"");
    const safeLast=Number.isFinite(sourceMs)&&sourceMs<=now;
    const last=reported?labels[reported]:saved&&safeLast?labels[saved]:null;
    const lastAt=last&&safeLast?sourceAt:null;
    const minutes=Number(a.interval_minutes),ttl=(Number.isFinite(minutes)&&minutes>0?Math.max(45,minutes*2):45)*60000;
    const goodStamp=value=>{const t=Date.parse(value||"");return Number.isFinite(t)&&t<=now&&now-t<=ttl;};
    if(a.provider_status&&a.provider_status!=="ok")return unknown("Datakällans status: "+a.provider_status,last);
    if(!goodStamp(a.received_at))return {...unknown("Mottagningstid saknas eller är för gammal",last,true),lastAt};
    if(a.source==="easy_stock"&&!goodStamp(a.source_state_updated_at))return {...unknown("Källans HA-tid saknas eller är för gammal",last,true),lastAt};
    if(!reported)return {...unknown("Ingen bekräftad handelsstatus",last),lastAt};
    return {state:reported,label:labels[reported],reason:"Rapporterad handelsstatus; ingen verifierad börskalender"};
  }
  focusEvidence(id,now=Date.now()){return this.sessionInfo(id,now).state;}
  sessionBadge(id,now=Date.now()){
    const info=this.sessionInfo(id,now);
    const kind=info.state==="open"?"open":["pre_market","post_market"].includes(info.state)?"extended":["closed","outside"].includes(info.state)?"closed":"unknown";
    const hint=info.reason+(info.last?" · Senast rapporterat: "+info.last:"")+(info.lastAt?" · Källans HA-tid: "+this.localTime(info.lastAt):"");
    return '<small class="session-pill session-'+kind+'" title="'+MI_ESC(hint)+'"><span class="session-dot" aria-hidden="true"></span>'+MI_ESC(info.label)+(info.stale?' · stale':"")+(info.stale&&info.last?' · last '+MI_ESC(info.last.split(" (")[0]):"")+'</small>';
  }
  marketGroups(ids,now=Date.now()){
    const labels={CRYPTO:"Crypto",US:"USA",SE:"Sweden",DE:"Germany",JP:"Japan",GB:"United Kingdom",HK:"Hong Kong",COMMODITIES:"Commodity futures",FX:"Forex",OTHER:"Other"};
    const order=Object.keys(labels),groups=new Map();
    for(const id of ids){const key=this.marketGroup(id);if(!groups.has(key))groups.set(key,{key,label:labels[key],ids:[]});groups.get(key).ids.push(id);}
    for(const g of groups.values()){
      const details=g.ids.map(id=>this.sessionInfo(id,now)),evidence=details.map(x=>x.state);
      const n=state=>evidence.filter(x=>x===state).length;
      g.active=n("open");g.extended=n("pre_market")+n("post_market");
      g.closed=n("closed")+n("outside");g.unknown=n("unknown");
      g.stale=details.filter(x=>x.stale).length;g.unavailable=details.filter(x=>x.unavailable).length;
      g.status=g.active?"active":g.extended?"extended":g.unknown?"unknown":"closed";
      g.pinned=this.marketPins.has(g.key);
      g.summary=[[g.active,"open"],[n("pre_market"),"pre"],[n("post_market"),"post"],[n("closed"),"closed"],[n("outside"),"outside"],[g.stale,"stale/unknown"],[g.unavailable,"unavailable"],[g.unknown-g.stale-g.unavailable,"unknown"]].filter(([count])=>count>0).map(([count,label])=>count+" "+label).join(" · ");
    }
    const priority={active:0,extended:1,unknown:2,closed:3};
    return [...groups.values()].sort((a,b)=>this.marketMode==="auto"?(priority[a.status]-priority[b.status]||Number(b.pinned)-Number(a.pinned)||order.indexOf(a.key)-order.indexOf(b.key)):order.indexOf(a.key)-order.indexOf(b.key));
  }
  marketExpanded(group){
    if(this.marketMode==="all")return true;
    if(this.marketPins.has(group.key))return true;
    // Header shortcuts can open a chart even when the market was collapsed.
    if(this.detailOpen&&group.ids.includes(this.selected))return true;
    if(Object.hasOwn(this.marketManual,group.key))return this.marketManual[group.key];
    return this.marketMode==="auto"?group.status==="active"||group.status==="extended"||group.status==="unknown":true;
  }
  saveMarketFocus(){
    try{localStorage.setItem("marketinsights.marketFocus",JSON.stringify({mode:this.marketMode,pins:[...this.marketPins],manual:this.marketManual}));}catch(e){}
  }
  setMarketMode(mode){
    if(!["auto","manual","all"].includes(mode))return;
    if(mode==="manual"&&this.marketMode!=="manual")for(const g of this.marketGroups(this.visibleEntities()))if(!Object.hasOwn(this.marketManual,g.key))this.marketManual[g.key]=this.marketExpanded(g);
    this.marketMode=mode;this.saveMarketFocus();this.render();
  }
  toggleMarketPin(key){
    if(this.marketPins.has(key))this.marketPins.delete(key);else this.marketPins.add(key);
    this.saveMarketFocus();this.render();
  }
  toggleMarketSection(key,expanded){
    if(this.marketMode==="all"||this.marketPins.has(key))return;
    // Explicitly collapsing the selected market also closes its detail.
    if(!expanded&&this.detailOpen&&this.visibleEntities().includes(this.selected)&&this.marketGroup(this.selected)===key){this.detailOpen=false;this.chartPanel=null;this.request++;}
    this.marketManual[key]=expanded;this.saveMarketFocus();this.render();
  }
  stockAttention(id,now=Date.now()){
    const a=this._hass?.states[id]?.attributes||{},f=a.stock_attention;
    if(this.category(id)!=="Stocks"||this.number(id)===null||f?.model_version!=="stock-focus-1.0.0"||f.status!=="partial"||!["daily_close","sampled_30m"].includes(f.profile)||!Number.isInteger(f.score)||f.score<0||f.score>100||f.score%5!==0||f.coverage_weight_pct!==70)return null;
    const received=Date.parse(a.received_at||"");
    const ttl=Math.max(45,Number(a.interval_minutes||15)*2)*60000;
    if(!Number.isFinite(received)||received>now||now-received>ttl)return null;
    if(a.provider_status&&a.provider_status!=="ok")return null;
    const stamp=Date.parse(f.profile==="daily_close"?f.as_of+"T00:00:00Z":f.as_of);
    if(!Number.isFinite(stamp)||stamp>now)return null;
    if(f.profile==="sampled_30m"&&(now-stamp>90*60000||this.focusEvidence(id,now)!=="open"))return null;
    // Daily dates are exchange dates; allow UTC date offsets, never claim live.
    if(f.profile==="daily_close"){
      let date;
      try{date=new Intl.DateTimeFormat("en-CA",{timeZone:a.market_timezone||"America/New_York",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date(now));}catch(e){return null;}
      const parts=Object.fromEntries(date.map(x=>[x.type,x.value])),today=Date.parse(parts.year+"-"+parts.month+"-"+parts.day+"T00:00:00Z");
      if(!Number.isFinite(today)||stamp>=today||today-stamp>4*86400000)return null;
    }
    return f;
  }
  stockFocusRows(ids,market,now=Date.now()){
    if(this.stockFocusMode==="original")return ids;
    const profiles=["daily_close","sampled_30m"],ranked=[],missing=[];
    const values=new Map(ids.map(id=>[id,this.stockAttention(id,now)]));
    for(const profile of profiles){
      const key=market+":"+profile,previous=this.stockFocusOrder[key]||[];
      const current=ids.filter(id=>values.get(id)?.profile===profile);
      // Preserve prior relative order for small changes; only pass a rival
      // with a lead of at least two five-point bands.
      const currentSet=new Set(current);
      const sorted=previous.filter(id=>currentSet.has(id));
      for(const id of current.filter(id=>!sorted.includes(id)).sort((a,b)=>values.get(b).score-values.get(a).score||a.localeCompare(b)))sorted.push(id);
      for(let i=1;i<sorted.length;i++){let j=i;while(j>0&&values.get(sorted[j]).score-values.get(sorted[j-1]).score>=10){[sorted[j-1],sorted[j]]=[sorted[j],sorted[j-1]];j--;}}
      this.stockFocusOrder[key]=sorted;ranked.push(...sorted);
    }
    for(const id of ids)if(!values.get(id))missing.push(id);
    return [...ranked,...missing];
  }
  stockFocusBadge(id,now=Date.now()){
    if(this.category(id)!=="Stocks"||this.stockFocusMode!=="focus")return "";
    const f=this.stockAttention(id,now);
    if(!f){this.stockFocusHighlights.delete(id);return '<small class="rowmeta">Attention —</small>';}
    const highlight=f.score>=(this.stockFocusHighlights.has(id)?50:60);
    if(highlight)this.stockFocusHighlights.add(id);else this.stockFocusHighlights.delete(id);
    const arrow=({up:"↑",down:"↓",flat:"→"})[f.direction]||"";
    const profile=f.profile==="daily_close"?"1D close":"30m sample";
    const details=["Attention, not a trading signal",profile,"as of "+f.as_of,"70% feature coverage","Move "+f.move_pct+"%","Momentum "+f.momentum_pct+"%","Breakout "+f.breakout,"Volatility "+f.volatility_pct+"%","Missing: "+(f.missing_features||[]).join(", ")].join(" · ");
    return '<small class="focus-score '+(highlight?"focus-highlight":"")+'" title="'+MI_ESC(details)+'">Focus '+f.score+' '+MI_ESC(arrow)+' · '+profile+'</small>';
  }
  marketFocus(es,id,detail=""){
    const now=Date.now(),groups=this.marketGroups(es,now);
    // The full-width detail is a grid sibling, never part of a narrow tile.
    const detailBlock=key=>'<div class="focus-detail" data-detail-market="'+MI_ESC(key)+'">'+detail+'</div>';
    const anchored=detail&&groups.some(g=>g.ids.includes(id));
    const detached=detail&&!anchored?detailBlock(this.marketGroup(id)):"";
    if(!groups.length)return detached+'<div class="panel muted">No configured instruments</div>';
    const infoOpen=this.open.has("market-focus-info");
    const control=(items,selected,attr)=>items.map(([key,label])=>'<button '+attr+'="'+key+'" class="'+(selected===key?"active":"")+'" aria-pressed="'+(selected===key)+'">'+label+'</button>').join("");
    const controls='<div class="focus-toolbar"><div class="focus-control" role="group" aria-label="Market Focus"><span class="focus-label"><span aria-hidden="true">◎</span> MARKET FOCUS</span><div class="ranges">'+control([["auto","Auto"],["manual","Manual"],["all","All"]],this.marketMode,"data-market-mode")+'<button data-market-reset title="Clear manual expansion overrides" aria-label="Clear manual expansion overrides">↺</button></div></div>'+(es.some(e=>this.category(e)==="Stocks")?'<div class="focus-control" role="group" aria-label="Stock Focus"><span class="focus-label"><span aria-hidden="true">⊕</span> STOCK FOCUS</span><div class="ranges">'+control([["focus","Focus"],["original","Original"]],this.stockFocusMode,"data-stock-focus")+'</div></div>':"")+'<button class="focus-info-button" data-market-info aria-label="Market and stock focus information" aria-expanded="'+infoOpen+'" title="Market and stock focus information">ⓘ</button></div>';
    const flags={US:"🇺🇸",SE:"🇸🇪",DE:"🇩🇪",JP:"🇯🇵",GB:"🇬🇧",HK:"🇭🇰"};
    const sections=groups.map(g=>{
      const expanded=this.marketExpanded(g),locked=this.marketMode==="all"||g.pinned;
      const title='<span>'+(flags[g.key]?'<span class="focus-flag" aria-hidden="true">'+flags[g.key]+'</span> ':"")+MI_ESC(g.label)+'</span><small>'+MI_ESC(g.summary)+'</small>';
      const widthClass=!expanded?"":g.ids.length>=4?" focus-wide focus-full":g.ids.length===3?" focus-wide":g.ids.length===2?" focus-pair":" focus-single";
      return '<div class="focus-market'+widthClass+'"><div class="focus-heading"><button class="focus-expand" data-market-toggle="'+g.key+'" data-expanded="'+expanded+'" aria-expanded="'+expanded+'" '+(locked?"disabled":"")+'>'+title+'<span aria-hidden="true">'+(expanded?"▾":"▸")+'</span></button><button class="focus-pin '+(g.pinned?"active":"")+'" data-market-pin="'+g.key+'" aria-pressed="'+g.pinned+'" title="'+(g.pinned?"Unpin":"Pin expanded")+'">'+(g.pinned?"★":"☆")+'</button></div>'+(expanded?'<div class="focus-body"><div class="muted">'+MI_ESC(this.sourceSummary(g.ids))+'</div><div class="grid focus-assets">'+this.tiles(g.ids.some(e=>this.category(e)==="Stocks")?this.stockFocusRows(g.ids,g.key,now):g.ids,id,now)+'</div></div>':"")+'</div>'+(detail&&g.ids.includes(id)?detailBlock(g.key):"");
    }).join("");
    return controls+'<div class="focus-help muted" '+(infoOpen?"":"hidden")+'>Provider evidence only · no verified exchange calendar · unknown is not closed; stale source evidence is marked unknown. Stock Focus measures attention, not a trading signal. Mini-chart colour follows the visible period; prev close percentages retain their own reference.</div>'+detached+'<div class="focus-groups">'+sections+'</div>';
  }
  marketStatus(id,now=Date.now()){
    const info=this.sessionInfo(id,now);
    return info.label+(info.stale?" · stale":"")+(info.stale&&info.last?" · last "+info.last.split(" (")[0]:"");
  }
  sparkline(id){
    const p=this.sparkPoints[id]||[];
    if(p.length===1)return '<span class="sparkempty">1 observation · inväntar historik</span>';
    if(p.length<2)return '<span class="sparkempty">Ingen historik</span>';
    const lo=Math.min(...p.map(x=>x.v)),hi=Math.max(...p.map(x=>x.v)),span=hi-lo,t0=p[0].t,dt=p.at(-1).t-t0||1;
    const category=this.category(id),segments=[];let segment=[];
    const gapLimit=["Stocks","Indices","Commodities"].includes(category)?(["Stocks","Commodities"].includes(category)?90:45)*MI_MINUTE:this.chartCadence(id,"observed")*1.75;
    for(const [i,x] of p.entries()){if(i&&x.t-p[i-1].t>gapLimit){segments.push(segment);segment=[];}segment.push((2+96*(x.t-t0)/dt)+","+(span?28-24*(x.v-lo)/span:16));}if(segment.length)segments.push(segment);
    const delta=p.at(-1).v-p[0].v;
    const color=delta>0?"#48dcb6":delta<0?"#fa778a":"#91a5bd";
    return '<svg class="sparkline" viewBox="0 0 100 32" preserveAspectRatio="none" role="img" aria-label="'+(["Stocks","Indices","Commodities"].includes(category)?"Senaste observerade handelsperiod":"Lokal kurshistorik, upp till 24 timmar")+'">'+segments.map(points=>points.length===1?'<circle cx="'+points[0].split(",")[0]+'" cy="'+points[0].split(",")[1]+'" r="1.5" fill="'+color+'"/>':'<polyline points="'+points.join(" ")+'" fill="none" stroke="'+color+'" stroke-width="1.5" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>').join("")+'</svg>';
  }
  coinIcon(id){const coin=this.coinId(id);if(typeof coin!=="string"||!/^[a-z0-9][a-z0-9_-]{0,119}$/.test(coin))return "";return '<span class="coin-icon"><span aria-hidden="true">'+MI_ESC(this.label(id).slice(0,3))+'</span><img alt="" loading="lazy" src="/market_insights/icons/'+encodeURIComponent(coin)+'.png"></span>';}
  ticker(){
    const items=this.entities().filter(id=>this.category(id)!=="Forex"&&(this.category(id)!=="Indices"||this.indexPref(id,"ticker"))).map(id=>{const v=this.displayValue(id),raw=this.trendValue(id),t=Number.isFinite(raw)?Math.round(raw*100)/100:raw;return '<span class="tickeritem">'+this.coinIcon(id)+'<strong>'+MI_ESC(this.label(id))+'</strong> '+(v===null?"—":MI_ESC(this.priceText(id,v)+" "+this.displayUnit(id)))+' <span class="'+(t>0?"up":t<0?"down":"muted")+'">'+(Number.isFinite(t)?(t>0?"+":"")+MI_NUM(t)+" %":"—")+'</span></span>';}).join("");
    if(!items)return "";
    return '<div class="tickerbar"><div class="tickerclip"><div class="tickertrack '+(this.tickerPaused?"paused":"")+'"><div class="tickersegment">'+items+'</div><div class="tickersegment" aria-hidden="true">'+items+'</div></div></div><button data-ticker-pause aria-label="'+(this.tickerPaused?"Starta ticker":"Pausa ticker")+'" title="Pausa/starta ticker">'+(this.tickerPaused?"▶":"Ⅱ")+'</button></div>';
  }
  tiles(es,id,now=Date.now()){
    return es.map(e=>{
      const value=this.displayValue(e),unit=this.displayUnit(e),secondary=this.usdPrice(e);
      const heading='<small class="asset-label">'+this.coinIcon(e)+'<span>'+MI_ESC(this.label(e))+'</span></small>';
      const quote='<div class="asset-quote"><strong>'+(value===null?"—":this.priceText(e,value))+'</strong><small>'+MI_ESC(unit)+'</small></div>';
      const details='<div class="asset-details">'+this.trend(e)+this.sessionBadge(e,now)+'</div>';
      const extra=this.signalBadge(e)+this.stockFocusBadge(e,now);
      return '<button class="asset compact '+(e===id&&this.detailOpen?"active":"")+'" data-entity="'+MI_ESC(e)+'" aria-expanded="'+(e===id&&this.detailOpen)+'">'+heading+quote+(secondary?'<div class="asset-secondary">'+secondary+'</div>':"")+this.sparkline(e)+details+(extra?'<div class="asset-extra">'+extra+'</div>':"")+'</button>';
    }).join("")||'<div class="muted">Inga MarketInsights-prissensorer hittades.</div>';
  }
  trend(id){
    const raw=this.trendValue(id),v=Number.isFinite(raw)?Math.round(raw*100)/100:raw,span=this.trendSpans[id];
    if(!Number.isFinite(v))return '<span class="trend muted">—</span>';
    if(this._hass?.states[id]?.attributes?.international_equity===true||["Indices","Commodities"].includes(this.category(id)))return '<span class="trend '+(v>0?"up":v<0?"down":"muted")+'" title="Mot föregående handelsdags stängning">'+(v>0?"+":"")+MI_NUM(v)+' % <small class="trend-duration">· prev close</small></span>';
    const duration=this.spanLabel(span);
    return '<span class="trend '+(v>0?'up':v<0?'down':'muted')+'" title="'+(this.category(id)==="Stocks"?"Kursförändring inom senaste observerade handelsperiod":"Kursförändring mellan första och sista tillgängliga Recorder-värdet")+'">'+(v>0?'↗ +':v<0?'↘ ':'→ ')+MI_NUM(v,2)+' % <small class="trend-duration">('+MI_ESC(duration)+')</small></span>';
  }
  axisScale(values){
    const min=Math.min(...values),max=Math.max(...values),padding=max===min?Math.max(Math.abs(max)*.005,max===0?.001:Number.MIN_VALUE):(max-min)*.04;
    const raw=(max-min+2*padding)/4,base=10**Math.floor(Math.log10(raw)),step=([1,2,2.5,5,10].find(n=>n*base>=raw)||10)*base;
    const lo=Math.floor((min-padding)/step)*step,hi=Math.ceil((max+padding)/step)*step;
    const ticks=Array.from({length:Math.round((hi-lo)/step)+1},(_,i)=>lo+i*step);
    const digits=Math.max(0,Math.min(15,Math.ceil(-Math.log10(step))+1));
    return {lo,hi,ticks,digits};
  }
  axisGrid(scale,right=526,top=12,bottom=156){
    return scale.ticks.map(v=>{const y=bottom-(bottom-top)*(v-scale.lo)/(scale.hi-scale.lo);return '<line x1="12" x2="'+right+'" y1="'+y+'" y2="'+y+'" stroke="#ffffff" opacity=".12" stroke-dasharray="4 5"/><text x="'+(right+6)+'" y="'+(y+3)+'" font-size="9" fill="#91a5bd">'+MI_ESC(scale.digits>=15&&Math.abs(v)<1e-12&&v!==0?v.toExponential(3):MI_NUM(v,scale.digits))+'</text>';}).join("");
  }
  chartReference(id){
    return ["Stocks","Indices"].includes(this.category(id))?MI_REGULAR[this.marketGroup(id)]||null:null;
  }
  chartTimeMode(id){
    return this.chartReference(id)&&this.chartTimePreference!=="calendar"?"trading":"calendar";
  }
  setChartTime(mode){
    if(!["calendar","trading"].includes(mode)||mode===this.chartTimePreference)return;
    this.chartTimePreference=mode;
    try{localStorage.setItem("marketinsights.chartTime",mode);}catch(e){}
    this.render();
  }
  chartTimeControls(){
    if(!this.chartReference(this.selected))return "";
    const mode=this.chartTimeMode(this.selected);
    return '<div class="historycontrols chart-time-controls" role="group" aria-label="Grafens tidsaxel">'+[["trading","Handelstid"],["calendar","Kalendertid"]].map(([key,label])=>'<button data-chart-time="'+key+'" class="'+(mode===key?"active":"")+'" aria-pressed="'+(mode===key)+'">'+label+'</button>').join("")+'</div>';
  }
  chartCadence(id,resolution){
    if(resolution==="provider_daily"||resolution==="exchange_daily")return MI_DAY;
    if(["provider_hourly","last_per_utc_hour"].includes(resolution))return 60*MI_MINUTE;
    const value=Number(this._hass?.states[id]?.attributes?.interval_minutes);
    return (Number.isFinite(value)&&value>=1&&value<=1440?value:["Stocks","Forex"].includes(this.category(id))?30:15)*MI_MINUTE;
  }
  regularWindows(id,start,end){
    const ref=this.chartReference(id);
    if(!ref||!Number.isFinite(start)||!Number.isFinite(end)||end<=start||end-start>370*MI_DAY)return null;
    const [zone,sessions]=ref;
    // Use exchange-local dates and offsets, not the browser timezone or a fixed UTC offset.
    const fmt=new Intl.DateTimeFormat("en-GB",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"});
    const toUtc=(day,minute)=>{
      const wall=day+minute*MI_MINUTE;
      const parts=Object.fromEntries(fmt.formatToParts(new Date(wall)).filter(p=>p.type!=="literal").map(p=>[p.type,Number(p.value)]));
      const shown=Date.UTC(parts.year,parts.month-1,parts.day,parts.hour,parts.minute,parts.second);
      return wall+(wall-shown);
    };
    const windows=[];
    for(let day=Math.floor(start/MI_DAY)*MI_DAY-MI_DAY;day<=Math.floor(end/MI_DAY)*MI_DAY+MI_DAY;day+=MI_DAY){
      const weekday=new Date(day).getUTCDay();if(weekday===0||weekday===6)continue;
      for(const [open,close] of sessions){const a=toUtc(day,open),b=toUtc(day,close);windows.push([a,b]);}
    }
    return windows;
  }
  chartTimeline(id,points,mode=this.chartTimeMode(id),resolution=this.historyResolution){
    const entries=[],gaps=[],segments=[];let segment=[],position=0,wi=0;
    const daily=points.length>0&&points.every(p=>typeof p.day==="string"),cadence=this.chartCadence(id,daily?"exchange_daily":resolution);
    const windows=!daily&&points.length>1?this.regularWindows(id,points[0].t,points.at(-1).t):null;
    const trading=mode==="trading"&&!!this.chartReference(id)&&(daily||windows!==null);
    const regularOverlap=(a,b)=>{
      if(!windows)return null;
      while(wi<windows.length&&windows[wi][1]<=a)wi++;
      let total=0;
      for(let j=wi;j<windows.length&&windows[j][0]<b;j++)total+=Math.max(0,Math.min(b,windows[j][1])-Math.max(a,windows[j][0]));
      return total;
    };
    const nearReference=t=>{
      if(!windows)return false;
      let l=0,r=windows.length;
      while(l<r){const m=(l+r)>>1;if(windows[m][1]<t-cadence)l=m+1;else r=m;}
      return l<windows.length&&windows[l][0]<=t+cadence;
    };
    for(let i=0;i<points.length;i++){
      const p=points[i];let gap=null;
      if(i){
        const prev=points[i-1],delta=p.t-prev.t;
        let width=delta,kind=null,split=false,regular=null,off=0;
        if(daily){
          // Exchange-date closes: count intervening weekdays only, not intraday ticks.
          const days=Math.round(delta/MI_DAY),weekday=d=>{const w=new Date(d).getUTCDay();return w!==0&&w!==6;};
          if(days>1&&days<=370&&weekday(prev.t)&&weekday(p.t)){
            let weekdays=0;for(let t=prev.t+MI_DAY;t<=p.t;t+=MI_DAY)if(weekday(t))weekdays++;
            off=Math.max(0,(days-weekdays)*MI_DAY);regular=weekdays*MI_DAY;
            kind=weekdays>1?"missing":off>0?"outside":null;split=weekdays>1;
            if(trading&&off>0)width=regular;
          }else if(days>1){kind="unknown";split=true;}
        }else{
          // Hourly ledger points retain the actual last timestamp of each UTC hour;
          // two neighbouring occupied hour buckets are not a missing bucket.
          const missing=resolution==="last_per_utc_hour"?Math.floor(p.t/cadence)-Math.floor(prev.t/cadence)>1:delta>cadence*1.75;
          if(missing){
            regular=regularOverlap(prev.t,p.t);
            off=regular===null?0:Math.max(0,delta-regular);
            const referenceCompatible=regular!==null&&nearReference(prev.t)&&nearReference(p.t);
            kind=regular===null?(this.category(id)==="Crypto"?"missing":"unknown"):!referenceCompatible?"unknown":off>0&&regular<=cadence*1.75?"outside":"missing";
            split=true;
            // Keep any reference-session time at its true scale and a visible
            // nominal interval for the compressed off-session portion. If the
            // endpoints are outside the reference, leave the gap uncompressed.
            if(trading&&referenceCompatible&&off>0)width=regular+Math.min(off,cadence);
          }
        }
        if(kind)gap={index:i,from:prev.t,to:p.t,kind,split,compressed:width<delta,regular,off,start:position,end:position+width};
        position+=width;
      }
      if(gap){gaps.push(gap);if(gap.split&&segment.length){segments.push(segment);segment=[];}}
      const entry={point:p,u:position};entries.push(entry);segment.push(entry);
    }
    if(segment.length)segments.push(segment);
    const span=position||1;
    const x=u=>12+514*u/span;
    return {entries,segments,gaps,span,mode:trading?"trading":"calendar",x};
  }
  chartHit(layout,x){
    const a=layout.entries;if(!a.length)return null;
    const u=Math.max(0,Math.min(layout.span,(x-12)*layout.span/514));
    let l=0,r=a.length-1;
    while(l<r){const m=(l+r)>>1;if(a[m].u<u)l=m+1;else r=m;}
    const before=a[l-1],after=a[l],gap=l>0?(layout.gapsByIndex?layout.gapsByIndex.get(l):layout.gaps.find(g=>g.index===l)):null;
    if(gap&&u>before.u&&u<after.u){
      const left=layout.x(before.u),right=layout.x(after.u),edge=Math.min(3,(right-left)/4);
      if(x>left+edge&&x<right-edge)return {gap,x};
    }
    const entry=before&&u-before.u<=after.u-u?before:after;
    return {entry,x:layout.x(entry.u)};
  }
  chartGapLabel(g,daily=false){
    const reason=g.kind==="outside"?"Utanför ordinarie referenstid":g.kind==="missing"?"Lucka i observationsserien":"Lucka · orsak ej verifierad";
    const format=t=>daily?new Date(t).toISOString().slice(0,10):this.localTime(new Date(t).toISOString());
    return reason+" · "+format(g.from)+" – "+format(g.to)+" · "+this.spanLabel(g.to-g.from)+(g.compressed?" · komprimerad":"");
  }
  chartAxisLabels(layout,format){
    const a=layout.entries,positions=[];
    if(layout.mode==="calendar"){
      const first=a[0].point.t,last=a.at(-1).point.t;
      return [0,.25,.5,.75,1].map((f,i)=>({x:12+514*f,label:format(first+(last-first)*f),anchor:i===0?"start":i===4?"end":"middle"}));
    }
    // Labels on the compressed axis are always at real plotted observations.
    for(const f of [0,.25,.5,.75,1]){
      const target=f*layout.span;
      let l=0,r=a.length-1;while(l<r){const m=(l+r)>>1;if(a[m].u<target)l=m+1;else r=m;}
      const p=l>0&&target-a[l-1].u<=a[l].u-target?a[l-1]:a[l],x=layout.x(p.u);
      if(f===0||f===1||x>=105&&x<=433&&x-positions.at(-1).x>=90)positions.push({x,label:format(p.point.t),anchor:f===0?"start":f===1?"end":"middle"});
    }
    return positions;
  }
  chart(){
    const a=this.history;if(a.length<2)return '<div class="empty">'+(this.loading?"Hämtar historik…":MI_ESC(this.error||"Inväntar minst två historiska kursvärden"))+'</div>';
    const vals=a.map(p=>p.v),scale=this.axisScale(vals),dt=a.at(-1).t-a[0].t||1;
    const layout=this.chartTimeline(this.selected,a),y=v=>156-144*(v-scale.lo)/(scale.hi-scale.lo);
    const color=a.at(-1).v>=a[0].v?"#48dcb6":"#fa778a",daily=!!a[0].day;
    const format=t=>daily?new Date(t).toISOString().slice(0,10):new Intl.DateTimeFormat("sv-SE",{timeZone:this._hass?.config?.time_zone||"Europe/Stockholm",...(this.period===24&&dt<=86400000?{hour:"2-digit",minute:"2-digit"}:dt<=7*86400000?{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}:{month:"short",day:"numeric"})}).format(t);
    const xlabels=this.chartAxisLabels(layout,format).map(p=>'<text x="'+p.x+'" y="174" text-anchor="'+p.anchor+'" font-size="9" fill="#91a5bd">'+MI_ESC(p.label)+'</text>').join("");
    const gapBands=layout.gaps.map(g=>{
      const left=layout.x(g.start),right=layout.x(g.end),fill=g.kind==="outside"?"#91a5bd":"#eab86a",width=Math.max(2,right-left),x=Math.max(12,Math.min(526-width,(left+right-width)/2));
      return '<rect data-chart-gap="'+g.kind+'" x="'+x+'" y="12" width="'+width+'" height="144" fill="'+fill+'" opacity="'+(g.kind==="outside"?".08":".16")+'"><title>'+MI_ESC(this.chartGapLabel(g,daily))+'</title></rect>';
    }).join("");
    const counts=layout.gaps.reduce((r,g)=>(r[g.kind]++,r),{outside:0,missing:0,unknown:0});
    const gapLegend='<div class="chart-gap-legend muted">'+(layout.mode==="trading"?"Handelstid (ordinarie referensschema; helgdagar/avvikelser ej verifierade)":"Kalendertid")+(counts.outside?' · <span class="chart-gap-outside">■</span> '+counts.outside+' utanför referenstid':"")+(counts.missing?' · <span class="chart-gap-warning">■</span> '+counts.missing+' observationsluckor':"")+(counts.unknown?' · <span class="chart-gap-warning">■</span> '+counts.unknown+' luckor, okänd orsak':"")+'</div>';
    const prev=this._hass?.states[this.selected]?.attributes?.previous_close;
    const ref=typeof prev==="number"&&Number.isFinite(prev)&&this.period===24&&["Indices","Commodities"].includes(this.category(this.selected))&&prev>=scale.lo&&prev<=scale.hi?'<line x1="12" x2="526" y1="'+y(prev)+'" y2="'+y(prev)+'" stroke="#eab86a" stroke-dasharray="5 4"><title>Previous close</title></line>':"";
    return '<div class="chartwrap"><svg class="chart" viewBox="0 0 620 180" role="img" aria-label="Historisk kursgraf"><defs><linearGradient id="miGrad" x1="0" x2="0" y1="0" y2="1"><stop stop-color="'+color+'" stop-opacity=".28"/><stop offset="1" stop-color="'+color+'" stop-opacity="0"/></linearGradient></defs>'+this.axisGrid(scale)+gapBands+xlabels+layout.segments.map(seg=>{const xy=seg.map(e=>[layout.x(e.u),y(e.point.v)]),line=xy.map(p=>p.join(",")).join(" ");return xy.length===1?'<circle cx="'+xy[0][0]+'" cy="'+xy[0][1]+'" r="2" fill="'+color+'"/>':'<polygon points="'+xy[0][0]+',156 '+line+' '+xy.at(-1)[0]+',156" fill="url(#miGrad)"/><polyline points="'+line+'" fill="none" stroke="'+color+'" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>';}).join("")+ref+'<g data-crosshair visibility="hidden" pointer-events="none"><line data-cross-line y1="12" y2="156" stroke="#91a5bd" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/><circle data-cross-point r="3.5" fill="#e9f1fc" stroke="'+color+'" stroke-width="1.5"/></g></svg><div class="charttip" hidden></div></div><div class="axis"><span>'+MI_ESC(this.historyUnit())+'</span><span>'+this.priceText(this.selected,Math.min(...vals))+' – '+this.priceText(this.selected,Math.max(...vals))+'</span></div>'+gapLegend;
  }
  bindChartHover(){
    const svg=this.shadowRoot.querySelector(".chart"),tip=this.shadowRoot.querySelector(".charttip");
    if(!svg||!tip||this.history.length<2)return;
    const points=this.history,layout=this.chartTimeline(this.selected,points);
    layout.gapsByIndex=new Map(layout.gaps.map(g=>[g.index,g]));
    const scale=this.axisScale(points.map(p=>p.v));
    const group=svg.querySelector("[data-crosshair]"),line=svg.querySelector("[data-cross-line]"),dot=svg.querySelector("[data-cross-point]");
    const hide=()=>{group.setAttribute("visibility","hidden");tip.hidden=true;};
    svg.addEventListener("pointerleave",hide);svg.addEventListener("pointercancel",hide);
    svg.addEventListener("pointermove",e=>{
      const matrix=svg.getScreenCTM();if(!matrix)return;
      const cursor=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse()),hit=this.chartHit(layout,cursor.x);
      if(!hit){hide();return;}
      const x=hit.x,p=hit.entry?.point,y=p?156-144*(p.v-scale.lo)/(scale.hi-scale.lo):Math.max(12,Math.min(156,cursor.y));
      line.setAttribute("x1",x);line.setAttribute("x2",x);
      dot.setAttribute("visibility",p?"visible":"hidden");
      if(p){dot.setAttribute("cx",x);dot.setAttribute("cy",y);}
      group.setAttribute("visibility","visible");
      tip.textContent=hit.gap?this.chartGapLabel(hit.gap,!!points[0].day):(p.day?p.day+" · handelsdatum":this.localTime(new Date(p.t).toISOString()))+" · "+this.priceText(this.selected,p.v)+" "+this.historyUnit();
      tip.hidden=false;
      const rect=svg.parentElement.getBoundingClientRect(),screen=new DOMPoint(x,y).matrixTransform(matrix);
      const left=Math.max(0,Math.min(rect.width-tip.offsetWidth,screen.x-rect.left+10));
      tip.style.left=left+"px";tip.style.top=Math.max(0,screen.y-rect.top-tip.offsetHeight-10)+"px";
    });
  }
  preseason(){
    const s=this._hass.states[this.config.preseason_entity||"sensor.marketinsights_preseason"];
    return s&&!["unknown","unavailable","error"].includes(s.state)?s:null;
  }
  tradeIdentity(){
    const a=this.preseason()?.attributes||{};
    return a.mode==="persistent_preseason"&&a.run_id&&a.as_of&&this.champStrategy?[a.run_id,this.champPeriod,this.champStrategy,a.as_of].join("|"):"";
  }
  async loadChampTrades(more=false){
    const key=this.tradeIdentity();
    if(!key||this.tab!=="Championship")return;
    if(more&&(this.tradeKey!==key||!this.tradeCursor||this.tradeLoading))return;
    if(!more){this.tradePages=[];this.tradeCursor=null;this.tradeError="";this.tradeKey=key;}
    const request=++this.tradeRequest,strategy=this.champStrategy,period=this.champPeriod,asOf=this.preseason().attributes.as_of;
    let cursor=more?this.tradeCursor:null,found=0,pages=0;
    this.tradeLoading=true;this.tradeError="";this.render();
    try{
      do{
        const args=new URLSearchParams({strategy,period,as_of:asOf});
        if(cursor)args.set("before",cursor);
        const data=await this._hass.callApi("GET","market_insights/championship_trades?"+args.toString());
        if(request!==this.tradeRequest||key!==this.tradeIdentity())return;
        if(data?.schema!==1||data.source!=="committed_simulated_fills"||data.simulation_only!==true||data.official!==false||data.strategy!==strategy||data.period!==period||data.run_id!==this.preseason()?.attributes?.run_id||Date.parse(data.report_as_of)!==Date.parse(asOf)||!Array.isArray(data.trades)||data.trades.some(t=>t.strategy!==strategy||t.execution?.status!=="filled")||(data.next_before!==null&&typeof data.next_before!=="string"))throw Error("Invalid trade response");
        this.tradePages.push(data);cursor=data.next_before;this.tradeCursor=cursor;found+=data.trades.length;pages++;
      }while(cursor&&found<50&&pages<16);
    }catch(e){if(request===this.tradeRequest&&key===this.tradeIdentity())this.tradeError="Kunde inte läsa transaktionerna. Rapporten kan ha uppdaterats; ladda om.";}
    finally{if(request===this.tradeRequest){this.tradeLoading=false;if(this.tab==="Championship")this.render();}}
  }
  champTrades(){
    if(!this.champStrategy)return "";
    const key=this.tradeIdentity(),valid=this.tradeKey===key,pages=valid?this.tradePages:[],rows=pages.flatMap(p=>p.trades);
    const fmt=v=>typeof v==="string"&&v.trim()&&Number.isFinite(Number(v))?Number(v).toLocaleString("sv-SE",{maximumFractionDigits:8}):"—";
    const body=rows.map(t=>{const e=t.execution||{};return '<tr><td>'+MI_ESC(this.localTime(e.executed_at))+'</td><td>'+MI_ESC(String(e.instrument||"").replace(/^crypto:/,"").toUpperCase())+'</td><td>'+MI_ESC(String(e.action||"").toUpperCase())+'</td><td>'+MI_ESC(fmt(e.quantity))+'</td><td>'+MI_ESC(fmt(e.execution_price))+'</td><td>'+MI_ESC(fmt(e.gross))+'</td><td>'+MI_ESC(fmt(e.fee))+'</td><td>'+MI_ESC(fmt(e.cash_delta))+'</td></tr>';}).join("");
    const loading=valid&&this.tradeLoading,error=valid?this.tradeError:"";
    let content=rows.length?'<div class="champ-scroll"><table class="champ-table trades-table"><thead><tr><th>Tid</th><th>Tillgång</th><th>Typ</th><th>Antal</th><th>Kurs SEK</th><th>Belopp SEK</th><th>Avgift SEK</th><th>Likvid SEK</th></tr></thead><tbody>'+body+'</tbody></table></div>':loading?'<div class="muted">Läser transaktioner…</div>':valid&&!error&&pages.length&&!this.tradeCursor?'<div class="muted">Inga genomförda transaktioner under perioden.</div>':'';
    const refresh=!valid||error||!pages.length?'<button data-trades-reload '+(loading?"disabled":"")+'>Ladda transaktioner</button>':"";
    const more=valid&&this.tradeCursor?'<button data-trades-more '+(loading?"disabled":"")+'>'+(loading?"Läser…":"Visa äldre")+'</button>':"";
    return '<div class="champ-trades"><div class="eyebrow analysis-subheading">SIMULERADE TRANSAKTIONER · '+MI_ESC(this.champPeriod.toUpperCase())+'</div><div class="muted">Endast sparade genomförda affärer · '+(valid&&pages.length?"till "+MI_ESC(this.localTime(pages[0].report_as_of)):"")+'</div>'+(error?'<div class="watch-error">'+MI_ESC(error)+'</div>':"")+content+'<div class="ranges">'+refresh+more+'</div>'+(valid&&this.tradeCursor?'<div class="muted">Äldre intervall återstår'+(!rows.length?"; ännu inga affärer hittade":"")+'.</div>':"")+'</div>';
  }
  championship(){
    const s=this.preseason(),a=s?.attributes||{},table=a.tables?.[this.champPeriod],rows=table?.standings||(this.champPeriod==="season"?a.standings:[])||[];
    if(!rows.length)return '<div class="muted">'+MI_ESC(s?.state||"Inväntar backend")+' · Preseason simulation</div>';
    const names={combined:"Combined Strategy",rsi:"RSI Trader",macd:"MACD Trader",momentum:"Momentum Trader",trend:"Trend Trader",buy_hold:"Buy & Hold",random:"Random Trader",cash_only:"Cash Only"};
    const num=(v,suffix="")=>Number.isFinite(v)?MI_NUM(v)+suffix:"—",signed=v=>Number.isFinite(v)?(v>0?"+":"")+MI_NUM(v)+" %":"—",color=v=>v>0?"up":v<0?"down":"muted",comparable=table?.comparable!==false;
    const selected=rows.find(r=>r.strategy===this.champStrategy),stats=selected?a.strategies?.[selected.strategy]:null;
    const header='<div class="eyebrow">'+(a.mode==="persistent_preseason"?"PERSISTENT PRESEASON":"RECORDED REPLAY")+' · '+MI_ESC(this.localTime(table?.as_of||a.as_of))+' · '+(comparable?"SIMULATION":"RANKING PAUSED")+'</div>';
    const body=rows.map(r=>{const t=a.strategies?.[r.strategy]||{},rank=comparable?r.rank:null;return '<tr class="'+(r.strategy===this.champStrategy?"champ-selected":"")+'"><td class="champ-rank '+(rank===1?"champ-leader":"")+'">'+MI_ESC(rank??"—")+'</td><td><button class="champ-driver" data-champ-strategy="'+MI_ESC(r.strategy)+'" aria-expanded="'+(r.strategy===this.champStrategy)+'">'+MI_ESC(names[r.strategy]||r.strategy)+'</button></td><td>'+MI_ESC(num(t.trades))+'</td><td class="'+color(r.return_pct)+' champ-return">'+MI_ESC(signed(r.return_pct))+'</td><td class="champ-equity">'+MI_ESC(num(r.equity," kr"))+'</td><td class="'+(t.max_drawdown_pct>0?"down":"muted")+'">'+MI_ESC(num(t.max_drawdown_pct," %"))+'</td></tr>';}).join("");
    const detail=selected?'<div class="champ-detail"><div class="line"><strong>'+MI_ESC(names[selected.strategy]||selected.strategy)+'</strong><button class="champ-driver" data-champ-strategy="'+MI_ESC(selected.strategy)+'" aria-label="Close strategy details">×</button></div><div class="eyebrow analysis-subheading">Season statistics</div>'+this.analysisRows([["Total trades",stats?.trades],["Total fees",Number.isFinite(stats?.fees)?num(stats.fees," kr"):null],["Season return",Number.isFinite(stats?.return_pct)?signed(stats.return_pct):null,color(stats?.return_pct)],["Season drawdown",Number.isFinite(stats?.max_drawdown_pct)?num(stats.max_drawdown_pct," %"):null,stats?.max_drawdown_pct>0?"down":""],["Valuation coverage",Number.isFinite(stats?.coverage)?num(stats.coverage*100," %"):null],["Win rate",Number.isFinite(stats?.win_rate_pct)?num(stats.win_rate_pct," %"):null],["Pending signals",stats?.pending],["Expired signals",stats?.expired],["Valuation status",selected.status]])+'<div class="muted">Committed equity history is available in Championship.</div></div>':"";
    return header+'<div class="champ-scroll"><table class="champ-table"><thead><tr><th scope="col">POS</th><th scope="col">STRATEGY</th><th scope="col">TRADES<small>Season</small></th><th scope="col">'+MI_ESC(this.champPeriod.toUpperCase())+' RETURN</th><th scope="col">EQUITY<small>Total</small></th><th scope="col">DD<small>Season</small></th></tr></thead><tbody>'+body+'</tbody></table></div>'+detail+(selected?this.champTrades():"");
  }
  isSwedishEquity(id){const a=this._hass?.states[id]?.attributes||{};return a.international_equity===true&&a.market_id==="SE"&&a.source==="easy_stock"&&a.instrument_id?.startsWith("equity:XSTO:")&&this.unit(id)==="SEK";}
  analysisFor(id){const a=this._hass?.states[id]?.attributes||{};if(a.international_equity===true)return this.isSwedishEquity(id)?a.daily_signal_analysis:null;return this.category(id)==="Stocks"?a.technical_analysis:this.category(id)==="Crypto"?this.preseason()?.attributes?.analysis?.["crypto:"+this.coinId(id)]:null;}
  displayAnalysisFor(id,now=Date.now()){
    const d=this.analysisFor(id),m=d?.monitoring;
    if(this.isSwedishEquity(id)){
      if(!d)return null;
      const a=this._hass.states[id].attributes,strategies=["combined","rsi","macd","momentum","trend"],computed=Date.parse(d.computed_at);
      const today=new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Stockholm",year:"numeric",month:"2-digit",day:"2-digit"}).format(now);
      const date=Date.parse(d.signal_at),age=(Date.parse(today)-date)/86400000;
      let status=d.status;
      const valid=d.model_version==="swedish-daily-1.0.0"&&d.instrument_id===a.instrument_id&&d.source==="easy_stock"&&d.currency==="SEK"&&d.timeframe==="1D close"&&d.watch_only===true&&d.simulation_only===true&&d.championship_eligible===false&&d.required_observations===50&&Number.isInteger(d.observations)&&d.observations>=0&&d.observations<=365&&Array.isArray(d.signals)&&d.signals.length===5&&d.signals.every((x,j)=>x&&x.strategy===strategies[j]&&["buy","sell","hold","blocked"].includes(x.action));
      if(!valid)status="invalid_source";
      else if(status==="ready"){
        if(d.observations<50||!Number.isFinite(d.sample_coverage)||d.sample_coverage<.9||d.sample_coverage>1||!Number.isInteger(d.max_consecutive_unobserved_weekdays)||d.max_consecutive_unobserved_weekdays<0||d.max_consecutive_unobserved_weekdays>4)status="insufficient_coverage";
        else if(!Number.isFinite(computed)||computed>now||now-computed>45*60000||!Number.isFinite(age)||age<1||age>4||[0,6].includes(new Date(date).getUTCDay())||!/^\d{4}-\d{2}-\d{2}$/.test(d.signal_at))status="stale";
        else if(a.provider_status!=="ok"||this.number(id)===null)status="quote_unavailable";
      }
      return {...d,status,signals:strategies.map((strategy,j)=>status==="ready"?d.signals[j]:{strategy,action:"blocked",reason:status||"invalid_source"})};
    }
    if(this.category(id)!=="Crypto"||d?.quality?.status!=="data_gaps"||m?.model_version!=="crypto-monitor-0.2.0"||m.monitoring_only!==true||m.simulation_only!==true||!["degraded","insufficient_coverage","warming_up","stale_or_missing_latest","invalid_series"].includes(m.status)||!Number.isInteger(m.observations)||m.observations<0||m.observations>96||m.required_observations!==96||!Number.isInteger(m.window_buckets)||m.window_buckets<96||m.window_buckets>120||m.window_minutes!==m.window_buckets*15||m.coverage!==m.observations/m.window_buckets||!Array.isArray(m.missing_buckets)||m.missing_buckets.length!==m.window_buckets-m.observations||!Array.isArray(m.signals))return d;
    if(m.status==="degraded"&&(m.observations!==96||m.window_buckets===96||m.max_consecutive_gaps<1||m.max_consecutive_gaps>4||!Number.isInteger(m.max_consecutive_gaps)))return d;
    const observed=Date.parse(m.latest_observed_at),received=Date.parse(m.latest_received_at),computed=Date.parse(m.computed_at),end=Date.parse(m.window_end),start=Date.parse(m.window_start);
    // The collector runs at quarter + 5 minutes, not on the boundary.
    // Keep only the last verified snapshot during a bounded refresh grace.
    // Its observation and calculation still have the original 30m age cap.
    const boundary=Math.floor(now/900000)*900000;
    const awaitingRefresh=end===boundary-900000&&now-boundary<420000;
    const fresh=[observed,received,computed,end,start].every(Number.isFinite)&&end-start===m.window_minutes*60000&&end===Math.floor(computed/900000)*900000&&observed<=received&&received<=computed&&computed<=now&&now-observed<=1800000&&now-computed<=1800000&&(end===boundary||awaitingRefresh)&&observed>=end-900000&&observed<end;
    const result={...m,quality:d.quality,watch_only:d.watch_only,strict_status:d.status,strict_observations:d.observations};
    if(m.status!=="degraded")return {...result,indicators:{},market_score:null,risk_score:null,signals:m.signals.map(x=>({...x,action:"blocked",reason:m.status}))};
    if(!fresh||this.number(id)===null)return {...result,status:"stale",indicators:{},market_score:null,risk_score:null,signals:(m.signals||[]).map(x=>({...x,action:"blocked",reason:"stale_or_missing_quote"}))};
    return {...result,awaiting_refresh:awaitingRefresh};
  }
  monitoringNote(d){
    if(!d?.monitoring_only)return "";
    const hours=Math.floor(d.window_minutes/60),minutes=d.window_minutes%60;
    const gaps=d.missing_buckets.length,period=hours+"h"+(minutes?" "+minutes+"m":"");
    const detail=period+" · "+gaps+" "+(gaps===1?"gap":"gaps")+" · "+(d.coverage*100).toFixed(2)+"% coverage";
    const blocked=d.watch_only?"Strict model blocked":"Championship blocked";
    return '<div class="monitoring-note" title="'+MI_ESC("Experimental monitoring · "+blocked+" · actual time coverage · no synthetic quotes"+(d.awaiting_refresh?" · awaiting scheduled refresh":""))+'"><div class="muted signal-meta">'+MI_ESC(detail)+'</div><div class="monitoring-status analysis-warm">'+MI_ESC("Experimental · "+blocked)+'</div>'+(d.awaiting_refresh?'<div class="muted signal-meta">Awaiting refresh</div>':"")+'</div>';
  }
  signalBadge(id){
    if((this._hass?.states[id]?.attributes?.international_equity===true&&!this.isSwedishEquity(id))||!["Crypto","Stocks"].includes(this.category(id)))return "";
    const d=this.displayAnalysisFor(id),s=d?.signals?.find(x=>x.strategy==="combined"),available=this.number(id)!==null;
    const daily=this.isSwedishEquity(id),monitoring=d?.monitoring_only===true,active=d?.status==="ready"||(monitoring&&d.status==="degraded");
    const action=available&&active&&["buy","sell","hold"].includes(s?.action)?s.action:null;
    const label=action?action.toUpperCase()+(daily?" · 1D":monitoring?" · DEGRADED":""):!available||d?.status==="stale_or_future"||s?.reason==="stale_or_missing_quote"?"STALE / MISSING":monitoring?(["stale","stale_or_missing_latest"].includes(d.status)?"STALE / MISSING":d.status==="degraded"?"DEGRADED · BLOCKED":"DATA GAPS"):d?.status==="insufficient_coverage"||d?.quality?.status==="data_gaps"?"DATA GAPS":d?.status?.startsWith("warming_up")?"WARMING UP":d?.status==="stale"?"STALE":daily&&d?.status==="quote_unavailable"?"STALE / MISSING":"NO SIGNAL";
    return '<span class="signalbadge '+(action==="buy"?"up":action==="sell"?"down":"muted")+'" title="'+MI_ESC([s?.reason,d?.timeframe,d?.currency,d?.signal_at,monitoring?"Experimental monitoring only; strict model blocked; "+d.observations+"/96 observed":null].filter(Boolean).join(" · "))+'">'+label+'</span>';
  }
  analysisRows(rows){
    return rows.filter(([,v])=>v!==null&&v!==undefined&&v!=="").map(([k,v,color])=>'<div class="kv"><span>'+MI_ESC(k)+'</span><span class="'+(color||"")+'">'+MI_ESC(typeof v==="number"?MI_NUM(v):v)+'</span></div>').join("");
  }
  analysisStatus(d){
    const status=String(d?.status||"waiting"),n=d?.observations,required=d?.required_observations,valid=Number.isFinite(n)&&Number.isFinite(required)&&required>0,pct=valid?Math.max(0,Math.min(100,n/required*100)):0,color=status==="ready"?"up":status.startsWith("warming")||status==="waiting"||status==="degraded"?"analysis-warm":"down";
    return '<div class="analysis-state '+color+'">'+MI_ESC(status.replaceAll("_"," ").toUpperCase())+'</div>'+(valid?'<div class="analysis-progress" role="progressbar" aria-label="Observation coverage" aria-valuenow="'+pct+'" aria-valuemin="0" aria-valuemax="100"><span class="'+color+'" style="width:'+pct+'%"></span></div><div class="muted">'+MI_ESC(n+" / "+required+" observations")+'</div>':"");
  }
  analysisDiagnostic(key,rows,foot=""){
    const body=this.analysisRows(rows);if(!body&&!foot)return "";
    return '<details class="analysis-diagnostics" data-section="'+MI_ESC(key)+'" '+(this.open.has(key)?"open":"")+'><summary>Source &amp; data diagnostics</summary><div class="details">'+body+(foot?'<div class="muted">'+MI_ESC(foot)+'</div>':"")+'</div></details>';
  }
  dailyTechnical(id){
    const a=this._hass?.states[id]?.attributes||{},d=a.daily_analysis;
    if(!["hybrid","international_daily"].includes(a.equity_mode))return "";
    const signal=this.isSwedishEquity(id)?this.displayAnalysisFor(id):null;
    const i=d?.indicators||{},pct=v=>Number.isFinite(v)?MI_NUM(v)+" %":null,sign=v=>Number.isFinite(v)?v>0?"up":v<0?"down":"muted":"",trend=d?.trend;
    const rows=[["Trend",trend,trend==="bullish"?"up":trend==="bearish"?"down":"muted"],["Last completed date",d?.last_date],["RSI 14",i.rsi14],["EMA 20",i.ema20],["EMA 50",i.ema50],["EMA 200",i.ema200],["MACD histogram",i.macd?.histogram,sign(i.macd?.histogram)],["Bollinger lower",i.bollinger20?.lower],["Bollinger upper",i.bollinger20?.upper]];
    const performance=[["5 sessions",pct(i.return_5_sessions_pct),sign(i.return_5_sessions_pct)],["20 sessions",pct(i.return_20_sessions_pct),sign(i.return_20_sessions_pct)],["60 sessions",pct(i.return_60_sessions_pct),sign(i.return_60_sessions_pct)],["Annualized volatility",pct(i.volatility_30_sessions_annualized_pct)],["Drawdown",pct(i.max_drawdown_pct),i.max_drawdown_pct>0?"down":""]];
    return '<div class="analysis-pane"><div class="eyebrow">DAILY ANALYSIS · EASY STOCK · 1D · '+MI_ESC(d?.currency||this.unit(id))+'</div>'+this.analysisStatus(d)+(d?.ema200_ready===true?'<div class="muted">EMA200 ready</div>':"")+this.analysisRows(rows)+(performance.some(([,v])=>v!=null)?'<div class="eyebrow analysis-subheading">Historical performance</div>'+this.analysisRows(performance):"")+this.analysisDiagnostic("analysis-daily-"+id,[["Source entity",d?.source_entity],["First date",d?.first_date],["Last completed date",d?.last_date],["Unobserved weekdays",d?.unobserved_weekdays],["Identity",d?.identity_status],["Adjustments",d?.adjustment_status],["Model",d?.model_version]],"Unobserved weekdays may include holidays. Exchange/type and corporate-action adjustments unverified.")+(signal?'<div class="eyebrow analysis-subheading">Simulated daily signals</div>'+this.analysisStatus(signal)+this.analysisRows([["Signal close",signal.signal_at],["Recent weekday coverage",Number.isFinite(signal.sample_coverage)?MI_NUM(signal.sample_coverage*100,1)+" %":null],["Missing weekdays",signal.unobserved_weekdays],["Momentum (5 observed sessions)",pct(i.return_5_sessions_pct)]])+signal.signals.map(s=>'<div class="kv"><span title="'+MI_ESC(s.reason)+'">'+MI_ESC(s.strategy)+'</span><span class="'+(s.action==="buy"?"up":s.action==="sell"?"down":"muted")+'">'+MI_ESC(s.action.toUpperCase())+'</span></div>').join("")+'<div class="muted">Experimental · 1D close · outside Championship · no orders</div>':'<div class="muted">Supplement only · no daily trade signal</div>')+'</div>';
  }
  technical(id){
    const data=this.displayAnalysisFor(id),daily=this.dailyTechnical(id),stock=this.category(id)==="Stocks";
    if(this._hass?.states[id]?.attributes?.international_equity===true)return daily||'<div class="muted">Daily analysis unavailable</div>';
    if(!data)return '<div class="analysis-grid '+(daily?"hybrid":"")+'"><div class="analysis-pane muted">Intraday-analys saknas för valt instrument.</div>'+daily+'</div>';
    const i=data.indicators||{},q=data.quality,coverage=data.monitoring_only?data.coverage:q?.coverage??data.sample_coverage,macd=i.macd?.histogram;
    const rows=[[data.monitoring_only?"Time coverage":"Sample coverage",Number.isFinite(coverage)?MI_NUM(coverage*100,1)+" %":null],["Missing buckets",data.monitoring_only?data.missing_buckets.length:q?.missing_buckets??data.missing_session_bins],["Market Score",data.market_score],[data.monitoring_only?"Observed Risk Score":"Risk Score",data.risk_score],["RSI 14",i.rsi14],["EMA 20",i.ema20],["EMA 50",i.ema50],["EMA 200",i.ema200],["MACD histogram",macd,macd>0?"up":macd<0?"down":""]];
    const diagnostics=[["Timeframe",data.timeframe],["Currency",data.currency],[data.monitoring_only?"Strict 24h window buckets":"Observed window buckets",q?q.observed_buckets+" / "+q.window_buckets:null],[data.monitoring_only?"Strict 24h gaps":"Data gaps",q?.internal_or_trailing_gaps],["Last gap end",q?.last_gap_end?this.localTime(q.last_gap_end):null],["Earliest contiguous recovery",q?.recovery_not_before?this.localTime(q.recovery_not_before):null],["Remaining contiguous buckets",q?.recovery_remaining_buckets],["Latest completed quote",q?.latest_observed_at?this.localTime(q.latest_observed_at):null],["Quote age (s)",q?.latest_age_seconds],["Signal at",data.signal_at?this.localTime(data.signal_at):null],["Model",data.model_version],["Adaptive window (minutes)",data.window_minutes],["Maximum consecutive gaps",data.max_consecutive_gaps],["Observed adjacent returns",data.adjacent_return_count],["Gap-spanning moves",data.gap_spanning_move_count]];
    return '<div class="analysis-grid '+(daily?"hybrid":"")+'"><div class="analysis-pane"><div class="eyebrow">'+MI_ESC((stock?"INTRADAY · TWELVE DATA":"TECHNICAL · COINGECKO")+" · "+(data.timeframe||"")+" · "+(data.currency||"SEK"))+'</div>'+this.analysisStatus(data)+this.monitoringNote(data)+this.analysisRows(rows)+'<div class="eyebrow analysis-subheading">Simulated signals</div>'+(data.watch_only?'<div class="muted">Watch only · utanför Championship</div>':"")+(data.signals||[]).map(s=>'<div class="kv"><span title="'+MI_ESC(s.reason)+'">'+MI_ESC(s.strategy)+'</span><span class="'+(s.action==="buy"?"up":s.action==="sell"?"down":"muted")+'">'+MI_ESC(s.action.toUpperCase())+'</span></div>').join("")+this.analysisDiagnostic("analysis-intraday-"+id,diagnostics,data.monitoring_only?"Experimental monitoring uses real observations only, no synthetic quotes. Risk and drawdown cover the adaptive horizon, and observed drawdown is a lower bound. Time coverage is data quality, not forecast confidence. Momentum requires the exact 60m bucket reference.": "")+'</div>'+daily+'</div>';
  }
  indexPref(id,key){return this.indexPrefs[this._hass?.states[id]?.attributes?.instrument_id]?.[key]!==false;}
  changeIndexPref(id,key,checked){const instrument=this._hass?.states[id]?.attributes?.instrument_id;if(!instrument?.startsWith("index:"))return;this.indexPrefs[instrument]={...this.indexPrefs[instrument],[key]:checked};try{localStorage.setItem("marketinsights.indexPrefs",JSON.stringify(this.indexPrefs));}catch(e){}this.render();}
  trendValue(id){if(this._hass?.states[id]?.attributes?.international_equity===true||["Indices","Commodities"].includes(this.category(id))){const v=this._hass?.states[id]?.attributes?.change_percent;return this.number(id)!==null&&typeof v==="number"&&Number.isFinite(v)?v:null;}return this.trends[id];}
  providerName(id){const a=this._hass?.states[id]?.attributes||{};return ({coingecko:"CoinGecko",twelve_data:"Twelve Data",easy_stock:"Easy Stock / Yahoo Finance",yahoo_finance:"Yahoo Direct"})[a.source]||a.source||"Unknown";}
  sourceTimes(id,now=Date.now()){
    const s=this._hass?.states[id],a=s?.attributes||{};
    const valid=v=>typeof v==="string"&&v.trim()&&Number.isFinite(Date.parse(v))&&Date.parse(v)<=now?v:null;
    const received=valid(a.received_at),observed=valid(a.observed_at),ha=valid(a.source_state_updated_at);
    // A HA state timestamp is evidence of a source snapshot, not an exchange quote time.
    const source=a.source==="easy_stock"||a.timestamp_kind==="ha_state_update"?ha:observed;
    const stamp=source&&(!received||Date.parse(source)<=Date.parse(received))?source:null;
    return {stamp,kind:a.source==="easy_stock"||a.timestamp_kind==="ha_state_update"?"Källans HA-tid":"Kurs observerad",received,entityUpdated:valid(s?.last_updated)};
  }
  sourceTimeTitle(id,now=Date.now()){
    const t=this.sourceTimes(id,now);
    return t.kind+": "+this.localTime(t.stamp)+" · Mottagen av MarketInsights: "+this.localTime(t.received)+" · MI-entitet uppdaterad: "+this.localTime(t.entityUpdated);
  }
  sourceTimeLabel(id,now=Date.now()){
    const t=this.sourceTimes(id,now);
    let time="—";
    if(t.stamp)try{time=new Intl.DateTimeFormat("sv-SE",{timeZone:this._hass?.config?.time_zone||"Europe/Stockholm",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).format(Date.parse(t.stamp));}catch(e){time=this.localTime(t.stamp);}
    return (t.kind==="Källans HA-tid"?"Källa HA":"Kurs")+": "+time;
  }
  sourceTimeBadge(id,now=Date.now()){
    return '<div class="asset-source muted" title="'+MI_ESC(this.sourceTimeTitle(id,now))+'">'+MI_ESC(this.sourceTimeLabel(id,now))+'</div>';
  }
  sourceChipSummary(ids,now=Date.now()){
    const rows=ids.map(id=>({id,...this.sourceTimes(id,now)}));
    const valid=rows.filter(r=>r.stamp).sort((a,b)=>Date.parse(a.stamp)-Date.parse(b.stamp));
    const missing=rows.length-valid.length;
    const fmt=row=>{try{return new Intl.DateTimeFormat("sv-SE",{timeZone:this._hass?.config?.time_zone||"Europe/Stockholm",day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).format(Date.parse(row.stamp));}catch(e){return this.localTime(row.stamp);}};
    const first=valid.length?fmt(valid[0]):"",last=valid.length?fmt(valid.at(-1)):"";
    const mixed=new Set(valid.map(r=>r.kind)).size>1;
    const kind=mixed?"Kurs / HA":valid[0]?.kind==="Källans HA-tid"?"Källa HA":"Kurs";
    const label=valid.length?kind+" "+first+(first!==last?"–"+last:"")+(missing?" · saknas "+missing:""):"Tid saknas";
    const detail=rows.map(r=>this.label(r.id)+": "+this.sourceTimeTitle(r.id,now)).join(" | ");
    return {label,detail};
  }
  sourceGroupStamp(ids,now=Date.now()){
    const groups=new Map();
    for(const id of ids){
      const t=this.sourceTimes(id,now),key=this.providerName(id)+" · "+t.kind;
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push({id,...t});
    }
    const parts=[];
    for(const [key,items] of groups){
      const valid=items.filter(x=>x.stamp),missing=items.length-valid.length;
      let label="saknas";
      if(valid.length){
        const ordered=valid.slice().sort((a,b)=>Date.parse(a.stamp)-Date.parse(b.stamp));
        const first=this.sourceTimeLabel(ordered[0].id,now),last=this.sourceTimeLabel(ordered.at(-1).id,now);
        label=first===last?first:first+" – "+last;
      }
      const detail=items.map(x=>this.label(x.id)+": "+this.sourceTimeTitle(x.id,now)).join(" | ");
      parts.push('<span title="'+MI_ESC(detail)+'">'+MI_ESC(key+" · "+label+(missing?" · saknas "+missing+"/"+items.length:""))+'</span>');
    }
    return parts.join(" / ");
  }
  sourceSummary(ids){return [...new Set(ids.map(id=>this.providerName(id)+(this._hass.states[id]?.attributes?.interval_minutes!=null?" · "+this._hass.states[id].attributes.interval_minutes+" min":"")))].join(" / ");}
  fxKey(id){return this._hass?.states[id]?.attributes?.instrument_id||this.label(id).toUpperCase().replaceAll("_","/");}
  fxVisible(id){const pairs=this.config?.forex_pairs;return this.config?.forex_header!==false&&(!Array.isArray(pairs)||pairs.includes(this.label(id).toUpperCase().replaceAll("_","/")))&&this.fxPrefs[this.fxKey(id)]!==false;}
  fxBar(){
    const ids=this.entities().filter(id=>this.category(id)==="Forex"&&this.fxVisible(id));
    if(!ids.length)return "";
    return '<div class="fxbar" aria-label="Forex">'+ids.map(id=>{const value=this.displayValue(id),raw=this.trendValue(id),t=value!==null&&Number.isFinite(raw)?Math.round(raw*100)/100:null;return '<button class="fxchip '+(this.detailOpen&&this.selected===id?"active":"")+'" data-fx-open="'+MI_ESC(id)+'" aria-expanded="'+(this.detailOpen&&this.selected===id)+'" title="'+MI_ESC(this.marketStatus(id)+" · "+this.sourceTimeTitle(id)+" · Recorder "+this.spanLabel(this.trendSpans[id]))+'"><span>'+MI_ESC(this.label(id))+'</span><strong>'+(value===null?"—":MI_ESC(this.priceText(id,value)))+'</strong><span class="'+(t>0?"up":t<0?"down":"muted")+'">'+(t===null?"—":(t>0?"↗ +":t<0?"↘ ":"→ ")+MI_NUM(t)+" %")+'</span></button>';}).join("")+'</div>';
  }
  openFx(id){if(!this.entities().includes(id)||this.category(id)!=="Forex")return;if(this.tab!=="Overview")this.switchTab("Overview");this.choose(id);}
  fxSettings(){const ids=this.entities().filter(id=>this.category(id)==="Forex");return ids.length?'<div class="panel"><div class="eyebrow">FOREX CHIPS · LOCAL BROWSER</div>'+ids.map(id=>'<div class="kv"><span>'+MI_ESC(this.label(id))+'</span><label><input type="checkbox" data-fx-pref="'+MI_ESC(id)+'" '+(this.fxPrefs[this.fxKey(id)]!==false?"checked":"")+'> Header</label></div>').join("")+'</div>':"";}
  changeFxPref(id,checked){if(!this.entities().includes(id)||this.category(id)!=="Forex")return;this.fxPrefs[this.fxKey(id)]=checked;try{localStorage.setItem("marketinsights.fxPrefs",JSON.stringify(this.fxPrefs));}catch(e){}this.render();}
  globalBar(){
    const ids=this.entities().filter(id=>this.category(id)==="Indices"&&this.indexPref(id,"header"));
    if(!ids.length)return "";
    return '<div class="globalbar" aria-label="Global Market Bar">'+ids.map(id=>{const value=this.displayValue(id),t=this.trendValue(id),v=t==null?null:Math.round(t*100)/100;return '<button class="indexchip" data-index-open="'+MI_ESC(id)+'" title="'+MI_ESC(this.marketStatus(id)+" · "+this.sessionInfo(id).reason+" · "+this.sourceTimeTitle(id))+'"><span>'+MI_ESC(this.label(id))+'</span><strong>'+(value==null?"—":MI_NUM(value))+'</strong><span class="'+(v>0?"up":v<0?"down":"muted")+'">'+(v==null?"—":(v>0?"+":"")+MI_NUM(v)+" %")+'</span><small>'+MI_ESC(this.marketStatus(id))+'</small></button>';}).join("")+'</div>';
  }
  providerWorkspace(){
    const categories=["Crypto","Stocks","Forex","Indices","Commodities"];
    return '<div class="panel"><div class="eyebrow">DATA PROVIDERS</div>'+categories.map(category=>{const ids=this.entities().filter(id=>this.category(id)===category);if(!ids.length)return '<div class="kv"><span>'+category+'</span><span>Not configured / no entities</span></div>';const valid=ids.filter(id=>this.number(id)!==null).length;return '<details data-section="provider-'+category+'" '+(this.open.has("provider-"+category)?"open":"")+'><summary>'+category+'<small>'+valid+'/'+ids.length+' available</small></summary><div class="details"><div class="muted">'+MI_ESC(this.sourceSummary(ids))+'</div>'+ids.map(id=>{const a=this._hass.states[id].attributes||{};return '<div class="kv"><span>'+MI_ESC(this.label(id))+'<small class="rowmeta">'+MI_ESC(a.source_entity||id)+'</small></span><span>'+MI_ESC(a.provider_status||(this.number(id)!==null?"available":"unavailable"))+'<small class="rowmeta">Received: '+MI_ESC(this.localTime(a.received_at))+'</small><small class="rowmeta">'+(a.timestamp_kind==="ha_state_update"?"HA state: "+MI_ESC(this.localTime(a.source_state_updated_at)):"Observed: "+MI_ESC(this.localTime(a.observed_at)))+'</small></span></div>';}).join("")+'</div></details>';}).join("")+'</div>';
  }
  indexSettings(){
    const ids=this.entities().filter(id=>this.category(id)==="Indices");
    return ids.length?'<div class="panel"><div class="eyebrow">INDEX DISPLAY · LOCAL BROWSER</div>'+ids.map(id=>'<div class="kv"><span>'+MI_ESC(this.label(id))+'</span><span><label><input type="checkbox" data-index-pref="header" data-index-id="'+MI_ESC(id)+'" '+(this.indexPref(id,"header")?"checked":"")+'> Header</label> <label><input type="checkbox" data-index-pref="ticker" data-index-id="'+MI_ESC(id)+'" '+(this.indexPref(id,"ticker")?"checked":"")+'> Ticker</label></span></div>').join("")+'</div>':"";
  }
  navigation(){
    return '<nav class="tabs" aria-label="MarketInsights workspace">'+["Overview","Crypto","Stocks","Indices","Commodities","Watchlist","Discovery","Signals","Championship","Backtesting","System"].map(t=>'<button data-tab="'+t+'" aria-pressed="'+(t===this.tab)+'" class="'+(t===this.tab?"active":"")+'">'+t+'</button>').join("")+'</nav>';
  }
  overview(){
    const categories=["Crypto","Stocks","Forex","Indices","Commodities"],selected=this.statusDetail;
    const chips=categories.map(t=>{
      const ids=this.entities().filter(id=>this.category(id)===t),valid=ids.filter(id=>this.number(id)!==null).length;
      const color=ids.length&&valid===ids.length?"#48dcb6":ids.length?"#eab86a":"#91a5bd";
      const status=!ids.length?"inte konfigurerad":valid===ids.length?"alla värden tillgängliga":"värden saknas";
      return '<button class="statusdot" data-status-detail="'+t+'" aria-expanded="'+(selected===t)+'" aria-label="'+MI_ESC(t+' · '+status+' · '+valid+'/'+ids.length)+'"><i class="dot" style="background:'+color+'" aria-hidden="true"></i>'+t+'</button>';
    }).join("");
    if(!categories.includes(selected))return '<div class="statuschips">'+chips+'</div>';
    const ids=this.entities().filter(id=>this.category(id)===selected),valid=ids.filter(id=>this.number(id)!==null).length,times=this.sourceChipSummary(ids);
    const rows=ids.map(id=>'<div class="status-detail-row"><strong>'+MI_ESC(this.label(id))+'</strong><span>'+MI_ESC(this.sourceTimeTitle(id))+'</span></div>').join("");
    return '<div class="statuschips">'+chips+'</div><div class="status-details" role="region" aria-label="'+MI_ESC(selected+' datastatus')+'"><div class="line"><strong>'+MI_ESC(selected)+' · '+valid+'/'+ids.length+'</strong><button data-status-close aria-label="Stäng datastatus">×</button></div><div class="muted">'+MI_ESC(times.label)+'</div><div class="muted">Tillgängliga värden kan vara gamla. Kontrollera tiderna nedan.</div>'+rows+(selected!=="Forex"?'<button data-status-navigate="'+selected+'">Visa '+selected+'</button>':"")+'</div>';
  }
  compactSignalCard(id,d){
    const signals=Array.isArray(d.signals)?d.signals:[],available=this.number(id)!==null;
    // Never present a cached actionable signal as current when price or analysis is unavailable.
    const current=available&&(d.status==="ready"||d.monitoring_only===true&&d.status==="degraded");
    const rows=signals.map(s=>({strategy:s.strategy,action:!current&&["buy","sell","hold"].includes(s.action)&&s.strategy!=="cash_only"?"blocked":s.action,reason:!current&&["buy","sell","hold"].includes(s.action)&&s.strategy!=="cash_only"?(!available?"price_unavailable":d.status||"analysis_unavailable"):s.reason}));
    const blocked=rows.filter(s=>s.action==="blocked"),reasons=[...new Set(blocked.map(s=>s.reason).filter(Boolean))],common=blocked.length>1&&reasons.length===1&&blocked.every(s=>s.reason===reasons[0])?reasons[0]:null;
    const label=v=>String(v||"unknown").replaceAll("_"," "),q=d.quality,remaining=q?.recovery_remaining_buckets,observation=Number.isFinite(d.observations)&&Number.isFinite(d.required_observations)&&d.required_observations>0?d.observations+" / "+d.required_observations:null;
    const meta=[d.monitoring_only?"15m · Adaptive":d.timeframe,d.currency,observation?observation+" obs":null,this.isSwedishEquity(id)?d.signal_at:null].filter(Boolean).join(" · ");
    const counts=["buy","sell","hold","blocked"].map(action=>[action,rows.filter(s=>s.action===action).length]).filter(([,n])=>n);
    const color=action=>action==="buy"?"up":action==="sell"?"down":action==="blocked"?"analysis-warm":"muted";
    return '<div class="panel signal-compact"><div class="signal-heading"><strong>'+MI_ESC(this.label(id))+'</strong>'+this.signalBadge(id)+'</div><div class="muted signal-meta">'+MI_ESC(meta)+'</div>'+this.monitoringNote(d)+(this.isSwedishEquity(id)?'<div class="muted signal-meta">Experimental · outside Championship</div>':"")+(!available?'<div class="signal-common down">Price unavailable · cached signals not current</div>':"")+(q&&!d.monitoring_only?'<div class="muted signal-meta">Window '+MI_ESC(q.observed_buckets??"—")+' / '+MI_ESC(q.window_buckets??"—")+' · gaps '+MI_ESC(q.internal_or_trailing_gaps??"—")+(Number.isFinite(remaining)?' · '+MI_ESC(remaining)+' remaining':"")+'</div>':"")+'<div class="signal-counts">'+counts.map(([action,n])=>'<span class="'+color(action)+'">'+n+' '+MI_ESC(action.toUpperCase())+'</span>').join("")+'</div>'+(common?'<div class="signal-common analysis-warm">'+blocked.length+' blocked · '+MI_ESC(label(common))+'</div>':"")+'<div class="signal-strategies">'+rows.map(s=>'<div class="signal-row"><span>'+MI_ESC(label(s.strategy))+'</span><span class="'+color(s.action)+'">'+MI_ESC(String(s.action||"unknown").toUpperCase())+'</span>'+(s.reason&&!(s.action==="blocked"&&s.reason===common)?'<small class="signal-reason">'+MI_ESC(label(s.reason))+'</small>':"")+'</div>').join("")+'</div>'+(!rows.length?'<div class="muted">No strategy signals</div>':"")+'</div>';
  }
  signalCenter(){
    const a=this.entities().filter(id=>this.analysisFor(id)).map(id=>[id,this.displayAnalysisFor(id)]);
    const groups=[["Crypto",a.filter(([id,d])=>this.category(id)==="Crypto"&&!d.watch_only)],["Stocks",a.filter(([id])=>this.category(id)==="Stocks"&&!this.isSwedishEquity(id))],["Stocks · Sweden · 1D",a.filter(([id])=>this.isSwedishEquity(id))],["Crypto Watchlist",a.filter(([id,d])=>this.category(id)==="Crypto"&&d.watch_only)]];
    return groups.filter(([name,items])=>items.length).map(([name,items])=>'<div style="grid-column:1/-1" class="eyebrow">'+name+'</div>'+items.map(([id,d])=>this.compactSignalCard(id,d)).join("")).join("")||'<div class="muted">Inväntar analysdata.</div>';
  }
  curveIdentity(){
    const s=this.preseason(),a=s?.attributes||{};
    if(a.mode!=="persistent_preseason"||!["active","ended","catching_up"].includes(s?.state)||!a.run_id||!a.as_of)return "";
    return [a.run_id,this.champPeriod,a.as_of].join("|");
  }
  validateChampCurve(data){
    const a=this.preseason()?.attributes||{},ids=["combined","rsi","macd","momentum","trend","buy_hold","random","cash_only"];
    if(data?.schema!==1||data.source!=="committed_valuations"||data.official!==false||data.currency!=="SEK"||data.interval_minutes!==15||data.run_id!==a.run_id||data.period!==this.champPeriod||data.report_as_of!==a.as_of||!Array.isArray(data.strategy_ids)||data.strategy_ids.join(",")!==ids.join(",")||!Array.isArray(data.points)||data.points.length>2977||data.point_count!==data.points.length)throw Error("Invalid curve response");
    const start=Date.parse(data.start),end=Date.parse(data.report_as_of),last=Date.parse(data.last_committed_at);
    if(!Number.isFinite(start)||!Number.isFinite(end)||start>end||end-start>31*86400000||!Number.isInteger((end-start)/900000)||data.points.length!==(end-start)/900000+(data.sealed===true?1:0))throw Error("Invalid curve range");
    if(data.points.length?(last!==start+(data.points.length-1)*900000):data.last_committed_at!==null)throw Error("Invalid final mark");
    for(const [i,p] of data.points.entries()){
      if(Date.parse(p.at)!==start+i*900000||!Array.isArray(p.equity)||p.equity.length!==8||p.equity.some(v=>v!==null&&(typeof v!=="string"||!v.trim()||!Number.isFinite(Number(v))||Number(v)<0)))throw Error("Invalid valuation");
    }
    for(const [i,id] of ids.entries())if(data.valid_points?.[id]!==data.points.filter(p=>p.equity[i]!==null).length)throw Error("Invalid valuation coverage");
    return data;
  }
  async loadChampCurve(force=false){
    if(this.tab!=="Championship"||!this._hass)return;
    const key=this.curveIdentity();
    if(!key){this.curveRequest++;this.curveData=null;this.curveKey="";this.curveLoading=false;this.curveError="";return;}
    if(!force&&this.curveKey===key)return;
    this.curveKey=key;const request=++this.curveRequest;this.curveLoading=true;this.curveData=null;this.curveError="";
    // No render before awaiting: callers already render the new loading state.
    try{
      const data=await this._hass.callApi("GET","market_insights/championship_curve?period="+encodeURIComponent(this.champPeriod));
      if(request!==this.curveRequest||key!==this.curveIdentity())return;
      this.curveData=this.validateChampCurve(data);
    }catch(e){if(request===this.curveRequest&&key===this.curveIdentity())this.curveError="Committed valuation history unavailable. Refresh to retry.";}
    finally{if(request===this.curveRequest){this.curveLoading=false;if(this.tab==="Championship")this.render();}}
  }
  championshipComparison(data){
    // Use identical committed endpoints and identical complete 24h return pairs for all strategies.
    const ids=data.strategy_ids,points=data.points,n=points.length,benchmark=ids.indexOf("buy_hold"),cash=ids.indexOf("cash_only");
    const returnPct=(a,b)=>{if(a===null||b===null||!(Number(a)>0))return null;const v=100*(Number(b)/Number(a)-1);return Number.isFinite(v)?v:null;};
    const period=ids.map((_,i)=>n>=2?returnPct(points[0].equity[i],points[n-1].equity[i]):null);
    const diff=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&Number.isFinite(a-b)?a-b:null;
    const mean=v=>v.reduce((sum,x)=>sum+x,0)/v.length;
    const deviation=v=>{const avg=mean(v);return Math.sqrt(v.reduce((sum,x)=>sum+(x-avg)**2,0)/(v.length-1));};
    const daily=ids.map(()=>[]);let possible=0;
    for(let i=96;i<n;i+=96){
      possible++;
      const returns=ids.map((_,j)=>returnPct(points[i-96].equity[j],points[i].equity[j]));
      if(returns.every(Number.isFinite))returns.forEach((v,j)=>daily[j].push(v));
    }
    const count=daily[0]?.length||0,ready=count>=14&&count/possible>=.90;
    const risk=ids.map((_,i)=>{
      if(!ready)return {volatility:null,sharpe:null};
      const sd=deviation(daily[i]),annual=sd*Math.sqrt(365);
      // Zero risk-free rate is a stated assumption, not current interest-rate data.
      return {volatility:Number.isFinite(annual)?annual:null,sharpe:Number.isFinite(sd)&&sd>1e-12?mean(daily[i])/sd*Math.sqrt(365):null};
    });
    const rows=ids.map((id,i)=>{
      let peak=null,drawdown=null,marks=0;
      for(const row of points){
        if(row.equity[i]===null)continue;
        const v=Number(row.equity[i]);marks++;
        peak=peak===null?v:Math.max(peak,v);
        if(peak>0)drawdown=Math.max(drawdown??0,100*(1-v/peak));
      }
      return {id,returnPct:period[i],vsBuyHold:diff(period[i],period[benchmark]),vsCash:diff(period[i],period[cash]),
        drawdown:marks>=2?drawdown:null,drawdownPartial:marks<n,marks,volatility:risk[i].volatility,
        sharpe:risk[i].sharpe,vsSharpe:diff(risk[i].sharpe,risk[benchmark]?.sharpe)};
    });
    return {rows,possible,count,ready};
  }
  championshipComparisonPanel(){
    const data=this.curveKey===this.curveIdentity()?this.curveData:null;
    if(!data)return "";
    const c=this.championshipComparison(data),names={combined:"Combined",rsi:"RSI",macd:"MACD",momentum:"Momentum",trend:"Trend",buy_hold:"Buy & Hold",random:"Random",cash_only:"Cash Only"};
    const num=(v,suffix="",signed=false)=>Number.isFinite(v)?(signed&&v>0?"+":"")+MI_NUM(v)+suffix:"—";
    const color=v=>Number.isFinite(v)?v>0?"up":v<0?"down":"muted":"muted";
    const rows=c.rows.map(r=>'<tr><td>'+MI_ESC(names[r.id])+'</td><td class="'+color(r.returnPct)+'">'+num(r.returnPct," %",true)+'</td><td class="'+color(r.vsBuyHold)+'">'+num(r.vsBuyHold," pp",true)+'</td><td class="'+color(r.vsCash)+'">'+num(r.vsCash," pp",true)+'</td><td class="muted">'+(r.drawdownPartial&&Number.isFinite(r.drawdown)?"≥ ":"")+num(r.drawdown," %")+'</td><td>'+num(r.volatility," %")+'</td><td>'+num(r.sharpe)+'</td><td class="'+color(r.vsSharpe)+'">'+num(r.vsSharpe,"",true)+'</td><td>'+r.marks+'/'+data.point_count+'</td></tr>').join("");
    return '<div class="panel"><div class="eyebrow">STRATEGY COMPARISON · '+MI_ESC(data.period.toUpperCase())+' · SIMULATION</div><div class="muted">Committed period through '+MI_ESC(this.localTime(data.last_committed_at))+' · no provisional mark</div><div class="champ-scroll"><table class="champ-table comparison-table"><thead><tr><th>Strategy</th><th>Return</th><th>vs Buy &amp; Hold</th><th>vs Cash</th><th>Observed DD</th><th>Daily vol.<small>annualized</small></th><th>Sharpe<small>annualized</small></th><th>Δ Sharpe<small>vs Buy &amp; Hold</small></th><th>Marks</th></tr></thead><tbody>'+rows+'</tbody></table></div><div class="muted">Common 24h endpoint returns: '+c.count+'/'+c.possible+' · '+(c.ready?"Experimental risk metrics":"Risk metrics unavailable · need ≥14 common daily returns and ≥90% coverage")+' · 365 days/year · risk-free assumption 0% · ≥ drawdown is a lower bound when marks are missing. Returns require both identical period endpoints. No forecast or change to standings.</div></div>';
  }
  champCurve(){
    const data=this.curveKey===this.curveIdentity()?this.curveData:null;
    const names={combined:"Combined",rsi:"RSI",macd:"MACD",momentum:"Momentum",trend:"Trend",buy_hold:"Buy & Hold",random:"Random",cash_only:"Cash Only"};
    const colors=["#48dcb6","#79a9ff","#eab86a","#ec89da","#c5e278","#fa778a","#b9a2ff","#aab8ca"];
    const refresh='<button data-curve-refresh '+(this.curveLoading?"disabled":"")+'>Refresh</button>';
    const heading='<div class="line"><div class="eyebrow">EQUITY CURVES · '+MI_ESC(this.champPeriod.toUpperCase())+' · SEK</div><div class="ranges">'+refresh+'</div></div>';
    if(!data)return '<div class="panel">'+heading+'<div class="muted">'+MI_ESC(this.curveLoading?"Loading committed valuations…":this.curveError||"Waiting for persistent preseason valuations")+'</div></div>';
    const ids=data.strategy_ids,visible=ids.filter(id=>!this.curveHidden.has(id)),points=data.points;
    const legend='<div class="curve-legend">'+ids.map((id,i)=>'<button data-curve-strategy="'+id+'" aria-pressed="'+visible.includes(id)+'" style="--curve-color:'+colors[i]+'"><i></i>'+MI_ESC(names[id])+' <small>'+data.valid_points[id]+'/'+data.point_count+'</small></button>').join("")+'<button data-curve-all>All</button></div>';
    const vals=points.flatMap(p=>ids.map((id,i)=>visible.includes(id)&&p.equity[i]!==null?Number(p.equity[i]):null)).filter(v=>v!==null);
    const footer='<div class="muted">Committed through '+MI_ESC(this.localTime(data.last_committed_at))+' · report '+MI_ESC(this.localTime(data.report_as_of))+' · '+data.point_count+' marks · '+(data.sealed?"sealed terminal included":"provisional cutoff excluded")+' · gaps are missing valuations</div>';
    if(!vals.length)return '<div class="panel">'+heading+legend+'<div class="muted">No visible committed valuations in this period</div>'+footer+'</div>';
    const scale=this.axisScale(vals),start=Date.parse(data.start),end=Date.parse(data.report_as_of);
    const x=t=>12+514*(t-start)/Math.max(900000,end-start),y=v=>145-120*(v-scale.lo)/(scale.hi-scale.lo);
    const lines=ids.map((id,i)=>{
      if(!visible.includes(id))return "";
      let segments=[],line=[];
      for(const p of points){
        if(p.equity[i]===null){if(line.length)segments.push(line);line=[];continue;}
        line.push([x(Date.parse(p.at)),y(Number(p.equity[i]))]);
      }
      if(line.length)segments.push(line);
      return segments.map(s=>s.length===1?'<circle cx="'+s[0][0]+'" cy="'+s[0][1]+'" r="2" fill="'+colors[i]+'"/>':'<polyline points="'+s.map(p=>p.join(",")).join(" ")+'" fill="none" stroke="'+colors[i]+'" stroke-width="'+(id===this.champStrategy?3:1.6)+'" vector-effect="non-scaling-stroke"><title>'+MI_ESC(names[id])+'</title></polyline>').join("");
    }).join("");
    return '<div class="panel">'+heading+legend+'<svg viewBox="0 0 620 160" class="equity-chart" role="img" aria-label="Committed simulated portfolio equity in SEK">'+this.axisGrid(scale,526,25,145)+lines+'</svg><div class="axis"><span>'+MI_ESC(this.localTime(data.start))+'</span><span>'+MI_ESC(this.localTime(data.report_as_of))+'</span></div>'+footer+'</div>';
  }
  champCatchup(s){
    if(s?.state!=="catching_up")return "";
    const a=s.attributes||{},start=Date.parse(a.tables?.season?.start),current=Date.parse(a.as_of),target=Date.parse(a.target_as_of),step=900000;
    const valid=[start,current,target].every(Number.isFinite)&&start<=current&&current<target&&(target-start)%step===0&&(current-start)%step===0;
    const done=valid?(current-start)/step:null,total=valid?(target-start)/step:null,pct=valid?Math.floor(done/total*1000)/10:null;
    return '<div class="champ-catchup"><div class="line"><strong>Historical catch-up</strong><span class="muted">'+(valid?MI_ESC(done+' / '+total+' intervals · '+pct+'%'):"In progress")+'</span></div>'+(valid?'<div class="analysis-progress" role="progressbar" aria-label="Historical catch-up" aria-valuenow="'+pct+'" aria-valuemin="0" aria-valuemax="100"><span class="up" style="width:'+pct+'%"></span></div>':"")+'<div class="line muted"><span>Calculated: '+MI_ESC(this.localTime(a.as_of))+'</span><span>Target: '+MI_ESC(this.localTime(a.target_as_of))+'</span></div></div>';
  }
  championshipWorkspace(){
    const s=this.preseason(),a=s?.attributes||{},r=a.official_readiness;
    const ready=r?'<div class="muted" style="margin-top:8px">2027 · '+MI_ESC(r.activation)+' · '+MI_ESC(r.rules_valid?"Rules verified":"Rules validation failed")+' · '+MI_ESC(r.data_ready_now?"Data ready now":"Data not ready")+'<small class="rowmeta">'+MI_ESC(this.localTime(r.start))+' · '+MI_ESC((r.blockers||[]).join(" · "))+'</small></div>':"";
    return '<div class="panel"><div class="eyebrow">STRATEGY CHAMPIONSHIP · PRESEASON</div><div class="ranges">'+["day","week","month","season"].map(t=>'<button data-champ="'+t+'" class="'+(t===this.champPeriod?"active":"")+'">'+t.toUpperCase()+'</button>').join("")+'</div>'+this.champCatchup(s)+this.championship()+'<div class="muted" style="margin-top:12px">Virtual trading · '+MI_ESC(a.mode==="persistent_preseason"?"Persistent preseason":"Recorded replay")+' · Official season disabled'+(s?.state==="catching_up"?" · Catching up to "+MI_ESC(this.localTime(a.target_as_of)):"")+'</div>'+ready+'</div>'+this.champCurve()+this.championshipComparisonPanel();
  }
  async loadDiscovery(){
    if(this.discoveryBusy)return;
    this.discoveryReadAt=Date.now();this.discoveryBusy=true;this.discoveryError="";this.render();
    try{this.discovery=await this._hass.callApi("GET","market_insights/discovery?type="+this.discoveryType);}
    catch(e){this.discoveryError="Kunde inte läsa Discovery-cache";if(this.discovery)this.discovery={...this.discovery,status:"stale"};}
    finally{this.discoveryBusy=false;if(this.tab==="Discovery")this.render();}
  }
  async addDiscovery(id){
    if(this.discoveryBusy)return;
    this.discoveryBusy=true;this.discoveryError="";this.render();
    try{await this._hass.callApi("POST","market_insights/watchlist",{action:"add",id,type:this.discoveryType});if(this.discovery)this.discovery.candidates=this.discovery.candidates.filter(r=>r.id!==id);this.discoveryError="Sparat i Watchlist. Integrationen laddas om.";}
    catch(e){this.discoveryError=e?.body?.error||"Tillägg misslyckades";}
    finally{this.discoveryBusy=false;this.render();}
  }
  discoveryTypeControls(){return '<div class="historycontrols">'+["crypto","stock"].map(t=>'<button data-discovery-type="'+t+'" '+(this.discoveryBusy?"disabled":"")+' class="'+(this.discoveryType===t?"active":"")+'">'+(t==="stock"?"Stocks":"Crypto")+'</button>').join("")+'</div>';}
  stockDiscoveryWorkspace(){const d=this.discovery||{},rows=d.candidates||[];return '<div class="panel"><div class="eyebrow">STOCK DISCOVERY · NASDAQ · USD</div>'+this.discoveryTypeControls()+'<div class="muted">Experimental · 8 predefined symbols · weekday post-close samples · Daily supplement from configured Easy Stock symbols in Hybrid mode; no fundamentals. Session score unchanged. Enable in integration options.</div><div class="historycontrols"><button data-discovery-refresh '+(this.discoveryBusy?"disabled":"")+'>Läs cache</button></div><div class="muted">'+MI_ESC(d.status||"waiting")+' · '+MI_ESC(d.freshness||"unknown")+' · result '+MI_ESC(d.result_day||"—")+' · '+MI_ESC(this.localTime(d.updated_at))+' · scan '+MI_ESC(d.scan_status||d.status||"waiting")+' · '+MI_ESC(d.attempted??0)+' attempts</div>'+(this.discoveryError?'<p>'+MI_ESC(this.discoveryError)+'</p>':"")+'<div class="labtable"><table><thead><tr><th>Instrument</th><th>USD</th><th>Session</th><th>Session score</th><th>Daily trend</th><th>RSI 14</th><th>20 sessions</th><th></th></tr></thead><tbody>'+rows.map(r=>'<tr><td>'+MI_ESC(r.symbol)+'<small class="rowmeta">'+MI_ESC(r.name)+' · '+MI_ESC(r.mic_code)+'</small></td><td>'+MI_NUM(r.price_usd)+'</td><td>'+MI_NUM(r.change_session)+' %</td><td>'+MI_NUM(r.score,1)+'</td><td>'+MI_ESC(r.daily_analysis?.status==="ready"?r.daily_analysis.trend:r.daily_analysis?.status||"not configured")+'<small class="rowmeta">'+MI_ESC(r.daily_analysis?.last_date||"—")+'</small></td><td>'+(Number.isFinite(r.daily_analysis?.indicators?.rsi14)?MI_NUM(r.daily_analysis.indicators.rsi14):"—")+'</td><td>'+(Number.isFinite(r.daily_analysis?.indicators?.return_20_sessions_pct)?MI_NUM(r.daily_analysis.indicators.return_20_sessions_pct)+" %":"—")+'</td><td><button class="discovery-add" data-discovery-add="'+MI_ESC(r.id)+'" '+(this.discoveryBusy||!["ok","partial"].includes(d.status)?"disabled":"")+'>+ Watch</button></td></tr>').join("")+'</tbody></table></div></div>';}
  discoveryWorkspace(){
    if(this.discoveryType==="stock")return this.stockDiscoveryWorkspace();
    const d=this.discovery||{},rows=[...(d.candidates||[])],key=this.discoverySort;
    rows.sort((a,b)=>key==="rank"?a.rank-b.rank:key==="trending"?Number(b.trending)-Number(a.trending)||b.score-a.score:(b[key]??-Infinity)-(a[key]??-Infinity)||a.rank-b.rank);
    const rounded=v=>v==null?null:Math.round(v*100)/100;const pct=v=>v==null?"—":(rounded(v)>0?"+":"")+MI_NUM(rounded(v))+" %",cls=v=>rounded(v)>0?"up":rounded(v)<0?"down":"muted";
    return '<div class="panel"><div class="eyebrow">CRYPTO DISCOVERY · COINGECKO · USD</div>'+this.discoveryTypeControls()+'<h3>Market scanner</h3><div class="muted">Top 100 market cap · min $100M market cap / $5M volume · Discovery Score v2 · 24h/7d momentum · volume bonus only when both trends are positive · not BUY/SELL. Stablecoin/wrapped/gold-backed filtering is best effort. No automatic additions.</div><div class="historycontrols"><button data-discovery-refresh '+(this.discoveryBusy?"disabled":"")+'>Läs cache</button><select data-discovery-sort>'+[["score","Discovery score"],["change_24h","24h movers"],["change_7d","7d movers"],["volume_usd","Volume"],["rank","Market cap rank"],["trending","Trending"]].map(([v,n])=>'<option value="'+v+'" '+(v===key?"selected":"")+'>'+n+'</option>').join("")+'</select></div><div class="muted">'+MI_ESC(d.status||"waiting")+' · '+MI_ESC(this.localTime(d.updated_at))+' · '+rows.length+' nya kandidater · Trending: '+MI_ESC(d.trending_status||"waiting")+'</div>'+(this.discoveryError?'<p>'+MI_ESC(this.discoveryError)+'</p>':"")+'<div class="labtable"><table><thead><tr><th>Instrument</th><th>Score</th><th>24H</th><th>7D</th><th>Volume USD</th><th></th></tr></thead><tbody>'+rows.slice(0,30).map(r=>'<tr><td>'+MI_ESC(r.symbol)+'<small class="rowmeta">'+MI_ESC(r.name)+' · #'+r.rank+(r.trending?" · TRENDING":"")+'</small></td><td>'+MI_NUM(r.score,1)+'</td><td class="'+cls(r.change_24h)+'">'+pct(r.change_24h)+'</td><td class="'+cls(r.change_7d)+'">'+pct(r.change_7d)+'</td><td>'+MI_NUM(r.volume_usd/1000000,1)+' M</td><td><button class="discovery-add" data-discovery-add="'+MI_ESC(r.id)+'" '+(this.discoveryBusy||d.status!=="ok"?"disabled":"")+'>+ Watch</button></td></tr>').join("")+'</tbody></table></div><div class="muted">Visar upp till 30 kandidater enligt vald sortering. Cache läses utan extra leverantörsanrop.</div></div>';
  }
  watchCanEdit(){return this._hass?.user?.is_admin!==false;}
  watchCapacity(type=this.watchType){
    return type==="swedish"?{used:this.watchReady?this.swedishRows.length:null,limit:this.swedishLimit}:type==="stock"?{used:this.twelveCount,limit:this.twelveLimit}:{used:this.watchReady?this.watchRows.length:null,limit:this.watchLimit};
  }
  watchFull(type=this.watchType){
    const c=this.watchCapacity(type);
    return Number.isInteger(c.used)&&Number.isInteger(c.limit)&&c.used>=c.limit;
  }
  watchSaved(id,type=this.watchType){
    return (type==="swedish"?this.swedishRows:type==="stock"?this.stockRows:this.watchRows).some(r=>r.id===id);
  }
  watchCoreItem(id,type=this.watchType){return type==="crypto"&&this.watchCore.includes(id);}
  watchSanitizeRows(rows){
    if(!Array.isArray(rows)||rows.some(r=>!r||typeof r.id!=="string"||!r.id||typeof r.symbol!=="string"||typeof r.name!=="string")||new Set(rows.map(r=>r.id)).size!==rows.length)throw Error("Invalid watchlist response");
    return rows;
  }
  watchCount(value){return Number.isSafeInteger(value)&&value>=0?value:null;}
  async loadWatchlist(){
    if(this.watchBusy)return;
    this.watchBusy=true;this.watchOperation="load";this.watchError="";if(this.tab==="Watchlist")this.render();
    try{
      const r=await this._hass.callApi("GET","market_insights/watchlist");
      const crypto=this.watchSanitizeRows(r.watchlist),stocks=this.watchSanitizeRows(r.stocks),swedish=this.watchSanitizeRows(r.swedish??[]);
      this.watchRows=crypto;this.stockRows=stocks;this.swedishRows=swedish;this.swedishLimit=this.watchCount(r.swedish_limit);this.internationalEnabled=r.international_enabled===true;this.watchCore=Array.isArray(r.core)?r.core.filter(x=>typeof x==="string"):[];
      this.watchLimit=this.watchCount(r.limit);this.twelveLimit=this.watchCount(r.twelve_limit);this.twelveCount=this.watchCount(r.twelve_count);this.watchReady=true;
    }catch(e){this.watchError="Kunde inte läsa aktuell bevakning."+(this.watchReady?" Tidigare sparad lista behålls.":" Försök igen när integrationen är tillgänglig."); }
    finally{this.watchBusy=false;this.watchOperation="";if(this.tab==="Watchlist")this.render();}
  }
  setWatchType(type){
    if(this.watchBusy||!["crypto","stock","swedish"].includes(type)||type===this.watchType)return;
    this.watchType=type;this.watchQuery="";this.watchResults=[];this.watchSearched=null;this.watchError="";this.watchNotice="";
    try{localStorage.setItem("marketinsights.watchType",type);}catch(e){}
    this.render();
    this.shadowRoot.querySelector?.("[data-watch-query]")?.focus({preventScroll:true});
  }
  watchQueryValid(query=this.watchQuery){return typeof query==="string"&&query.trim().length>=2&&query.trim().length<=100;}
  async searchWatch(){
    if(this.watchBusy||!this.watchQueryValid())return;
    const type=this.watchType,query=this.watchQuery.trim();
    this.watchBusy=true;this.watchOperation="search";this.watchError="";this.watchNotice="";this.watchResults=[];this.watchSearched=null;this.render();
    try{
      const r=await this._hass.callApi("GET","market_insights/watchlist?type="+type+"&query="+encodeURIComponent(query));
      if(this.watchType===type&&this.watchQuery.trim()===query){this.watchResults=this.watchSanitizeRows(r.results);this.watchSearched=query;}
    }catch(e){this.watchError=type==="swedish"?"Lokal Easy Stock-sökning misslyckades.":type==="stock"?"Aktiesökning misslyckades. Kontrollera Twelve Data och API-budget.":"Kryptosökning misslyckades. Kontrollera CoinGecko och API-budget.";}
    finally{this.watchBusy=false;this.watchOperation="";if(this.tab==="Watchlist")this.render();}
  }
  async changeWatch(action,id){
    const type=this.watchType;
    if(this.watchBusy||!this.watchReady||!this.watchCanEdit()||!["add","remove"].includes(action))return;
    if(action==="add"&&((type==="swedish"&&!this.internationalEnabled)||this.watchFull(type)||this.watchSaved(id,type)||this.watchCoreItem(id,type)||!this.watchResults.some(r=>r.id===id)))return;
    if(action==="remove"&&!this.watchSaved(id,type))return;
    this.watchBusy=true;this.watchOperation=action;this.watchNotice="";this.watchError="";this.render();
    try{
      const previousStocks=this.stockRows.length;
      const r=await this._hass.callApi("POST","market_insights/watchlist",{action,id,type});
      const crypto=this.watchSanitizeRows(r.watchlist),stocks=this.watchSanitizeRows(r.stocks);
      const swedish=this.watchSanitizeRows(r.swedish??this.swedishRows);
      const saved=(type==="swedish"?swedish:type==="stock"?stocks:crypto).some(row=>row.id===id);
      // Acknowledge only what the backend confirms. A reload-related GET failure
      // must not roll back this confirmed response or switch the search type.
      this.watchRows=crypto;this.stockRows=stocks;this.swedishRows=swedish;
      if(r.international_enabled!==undefined)this.internationalEnabled=r.international_enabled===true;
      if(Number.isInteger(this.twelveCount))this.twelveCount=Math.max(0,this.twelveCount+stocks.length-previousStocks);
      if(saved!==(action==="add"))throw Error("Watchlist response did not confirm the change");
      this.watchNotice=(action==="add"?"Tillagd":"Borttagen")+": "+id+" · Sparat. Integrationen laddas om.";
    }catch(e){this.watchError=e?.body?.error||"Ändring kunde inte bekräftas. Läs in listan igen.";}
    finally{this.watchBusy=false;this.watchOperation="";if(this.tab==="Watchlist")this.render();}
  }
  toggleOverview(id){if(this.hiddenOverview.has(id))this.hiddenOverview.delete(id);else this.hiddenOverview.add(id);try{localStorage.setItem("marketinsights.hiddenOverview",JSON.stringify([...this.hiddenOverview]));}catch(e){}this.render();}
  watchWorkspace(){
    const swedish=this.watchType==="swedish",stock=this.watchType==="stock",equity=stock||swedish,rows=swedish?this.swedishRows:stock?this.stockRows:this.watchRows,capacity=this.watchCapacity(),full=this.watchFull(),canEdit=this.watchCanEdit(),busy=this.watchBusy;
    const slots=Number.isInteger(capacity.used)&&Number.isInteger(capacity.limit),count=slots?capacity.used+" / "+capacity.limit:"—",remaining=slots?Math.max(0,capacity.limit-capacity.used):null;
    const buttonDisabled=busy||!canEdit||!this.watchReady;
    const info=r=>'<div class="watch-instrument"><strong>'+MI_ESC(r.symbol)+'</strong><span>'+MI_ESC(r.name)+'</span><small>'+MI_ESC(swedish?("Stockholm · "+r.id+" · SEK"):stock?("NASDAQ · "+(r.mic_code||"XNAS")+" · USD"):r.id)+'</small></div>';
    const savedRow=r=>{
      const key=swedish?r.instrument_id:stock?"equity:XNAS:"+r.id:r.id;
      return '<div class="watch-row watch-saved-row">'+info(r)+'<div class="watch-actions"><label class="overview-toggle"><input type="checkbox" data-overview-coin="'+MI_ESC(key)+'" '+(!this.hiddenOverview.has(key)?"checked":"")+'> Overview</label><button class="watch-remove" data-watch-action="remove" data-watch-id="'+MI_ESC(r.id)+'" aria-label="Ta bort '+MI_ESC(r.symbol)+'" '+(buttonDisabled?"disabled":"")+'>Ta bort</button></div></div>';
    };
    const resultRow=r=>{
      const watched=this.watchSaved(r.id),core=this.watchCoreItem(r.id),blocked=buttonDisabled||full||watched||core||(swedish&&!this.internationalEnabled);
      return '<div class="watch-row">'+info(r)+'<button class="watch-add" data-watch-action="add" data-watch-id="'+MI_ESC(r.id)+'" aria-label="'+MI_ESC((watched?"Bevakas: ":core?"Basvaluta: ":full?"Bevakningen full: ":"Lägg till ")+r.symbol)+'" '+(blocked?"disabled":"")+'>'+(watched?"✓ Bevakas":core?"Basvaluta":full?"Fullt":"+ Lägg till")+'</button></div>';
    };
    const types=[["crypto","Crypto","CoinGecko"],["stock","USA / Nasdaq","Twelve Data"],["swedish","Sverige / Stockholm","Easy Stock · SEK"]].map(([t,label,source])=>'<button class="watch-type '+(t===this.watchType?"active":"")+'" data-watch-type="'+t+'" aria-pressed="'+(t===this.watchType)+'" '+(busy?"disabled":"")+'><strong>'+label+'</strong><small>'+source+'</small></button>').join("");
    const messages=(this.watchError?'<div class="watch-message watch-error" role="alert">'+MI_ESC(this.watchError)+'</div>':"")+(this.watchNotice?'<div class="watch-message watch-success" role="status">'+MI_ESC(this.watchNotice)+'</div>':"");
    const resultTitle=this.watchSearched===null?"":'<div class="watch-section-title"><strong>Sökresultat</strong><small role="status">'+this.watchResults.length+' träffar · '+MI_ESC(this.watchSearched)+'</small></div>';
    const results=this.watchOperation==="search"?'<p class="watch-empty" role="status">Söker hos '+(swedish?"Easy Stock (lokalt)":stock?"Twelve Data":"CoinGecko")+'…</p>':this.watchSearched!==null?resultTitle+(this.watchResults.length?this.watchResults.map(resultRow).join(""):'<p class="watch-empty">Inga träffar.</p>'):"";
    return '<div class="panel watch-panel"><div class="watch-header"><div><h3>Watchlist</h3><div class="muted">Bevakning utanför Championship · historik bevaras</div></div><button class="watch-refresh" data-watch-refresh aria-label="Läs in bevakning igen" '+(busy?"disabled":"")+'>↻ Uppdatera</button></div><div class="watch-type-picker" role="group" aria-label="Välj instrumenttyp">'+types+'</div><div class="watch-capacity"><div><small>'+(swedish?"Lokala svenska aktier":stock?"Twelve Data · aktier + FX":"Extra kryptovalutor")+'</small><strong>'+count+'</strong></div>'+(remaining===null?'<span>Kapacitet ej hämtad</span>':'<span class="'+(full?"watch-full":"")+'">'+(full?"Bevakningen är full":remaining+" lediga platser")+'</span>')+'</div>'+(!canEdit?'<div class="watch-message">Administratör krävs för att lägga till eller ta bort instrument.</div>':"")+messages+(swedish?'<div class="muted">Söker endast bland konfigurerade Easy Stock-sensorer med .ST och SEK. Börs och instrumenttyp är inte verifierade. Inga Twelve Data-platser används.'+(!this.internationalEnabled?" Aktivera international equities i integrationens inställningar först.":"")+'</div>':"")+'<div class="watch-columns"><section class="watch-section"><div class="watch-section-title"><strong>Sök '+(equity?"aktier":"kryptovalutor")+'</strong><small>'+(swedish?"Stockholm · SEK":stock?"NASDAQ · USD":"CoinGecko")+'</small></div><label class="watch-search-label" for="mi-watch-query">'+(equity?"Aktienamn eller ticker":"Namn, symbol eller CoinGecko-ID")+'</label><div class="watch-search"><input id="mi-watch-query" data-watch-query type="search" maxlength="100" placeholder="'+(swedish?"Ex. Volvo eller VOLV-B.ST":stock?"Ex. Broadcom eller AVGO":"Ex. Bitcoin eller BTC")+'" value="'+MI_ESC(this.watchQuery)+'"><button data-watch-search '+(busy||!this.watchQueryValid()?"disabled":"")+'>'+(this.watchOperation==="search"?"Söker…":"Sök")+'</button></div>'+results+'</section><section class="watch-section"><div class="watch-section-title"><strong>Bevakade '+(equity?"aktier":"kryptovalutor")+'</strong><small>'+(this.watchReady?rows.length+" st":"—")+'</small></div>'+(rows.length?rows.map(savedRow).join(""):'<p class="watch-empty">'+(this.watchOperation==="load"?"Läser bevakning…":this.watchReady?"Inga extra instrument ännu.":"Bevakningen har inte lästs in.")+'</p>')+'</section></div></div>';
  }
  initLab(){
    if(this.lab)return;
    const end=Math.floor(Date.now()/900000)*900000;
    const local=t=>{const d=new Date(t);return new Date(t-d.getTimezoneOffset()*60000).toISOString().slice(0,16);};
    this.lab={start:local(end-86400000),end:local(end),coins:[...new Set(this.entities().map(id=>this.coinId(id)).filter(Boolean))],initial_cash:"10000",allocation_pct:"20",fee_bps:"10",spread_bps:"20"};
  }
  async refreshLabReports(){
    try{const r=await this._hass.callApi("GET","market_insights/backtests");this.labReports=r.reports||[];}
    catch(e){this.labError="Kunde inte läsa sparade rapporter";}
    if(this.tab==="Backtesting")this.render();
  }
  async runLab(){
    if(this.labBusy)return;
    this.labBusy=true;this.labError="";this.labResult=null;this.render();
    try{
      const {start,end,coins,initial_cash,allocation_pct,fee_bps,spread_bps}=this.lab;
      if(!coins.length)throw Error("Välj minst en kryptovaluta");
      const a=new Date(start),b=new Date(end);
      if(!Number.isFinite(+a)||!Number.isFinite(+b)||+a>=+b||+b>Date.now()||+b-+a>604800000||+a%900000||+b%900000)throw Error("Välj giltiga kvartstider, högst 7 dygn");
      this.labResult=await this._hass.callApi("POST","market_insights/backtests",{start:a.toISOString(),end:b.toISOString(),coins,policy:{initial_cash,allocation_pct,fee_bps,spread_bps}});
      await this.refreshLabReports();
    }catch(e){this.labError=e?.body?.error||e?.message||"Backtest misslyckades";}
    finally{this.labBusy=false;this.render();}
  }
  async loadLab(id){
    if(!id||this.labBusy)return;
    this.labBusy=true;this.labError="";this.render();
    try{this.labResult=await this._hass.callApi("GET","market_insights/backtests?id="+encodeURIComponent(id));}
    catch(e){this.labError="Kunde inte läsa rapport";}
    finally{this.labBusy=false;this.render();}
  }
  labChart(result){
    const points=result.snapshots||[],valid=points.filter(p=>p.equity!=null&&Number.isFinite(Number(p.equity)));
    if(valid.length<2)return '<div class="muted">Otillräcklig värderingshistorik</div>';
    const vals=valid.map(p=>Number(p.equity)),lo=Math.min(...vals),hi=Math.max(...vals),scale=this.axisScale(vals);
    const y=v=>145-120*(v-scale.lo)/(scale.hi-scale.lo);
    let segments=[],line=[];
    points.forEach((p,i)=>{if(p.equity==null||!Number.isFinite(Number(p.equity))){if(line.length)segments.push(line);line=[];return;}line.push((12+514*i/Math.max(1,points.length-1))+","+y(Number(p.equity)));});
    if(line.length)segments.push(line);
    return '<svg viewBox="0 0 620 160" style="width:100%" role="img" aria-label="Simulerad kapitalutveckling">'+this.axisGrid(scale,526,25,145)+segments.map(s=>'<polyline points="'+s.join(" ")+'" fill="none" stroke="#48dcb6" stroke-width="2" vector-effect="non-scaling-stroke"/>').join("")+'</svg><div class="axis"><span>'+MI_ESC(this.localTime(points[0].at))+'</span><span>'+MI_NUM(lo)+' – '+MI_NUM(hi)+' SEK</span><span>'+MI_ESC(this.localTime(points.at(-1).at))+'</span></div>';
  }
  labWorkspace(){
    this.initLab();
    const l=this.lab,r=this.labResult?.report,results=r?.results||[],selected=results.find(s=>s.strategy===this.labStrategy)||results[0];
    const names={combined:"Combined Strategy",rsi:"RSI Trader",macd:"MACD Trader",momentum:"Momentum Trader",trend:"Trend Trader",buy_hold:"Buy & Hold",random:"Random Trader",cash_only:"Cash Only"};
    const fmt=(v,suffix="")=>v==null?"—":MI_NUM(Number(v))+suffix;
    const field=(k,label,type="number",step="1")=>'<label>'+label+'<input data-lab="'+k+'" type="'+type+'" '+(type==="number"?'step="'+step+'" min="0"':'step="900"')+' value="'+MI_ESC(l[k])+'" '+(this.labBusy?"disabled":"")+'></label>';
    const sorted=[...results].sort((a,b)=>(b.final.return_pct==null?-Infinity:Number(b.final.return_pct))-(a.final.return_pct==null?-Infinity:Number(a.final.return_pct)));
    return '<div class="panel lab"><div class="eyebrow">STRATEGY LABORATORY · SIMULATION ONLY</div><h3>Recorded-data backtest</h3><div class="muted">SQLite · SEK · lokala tider i webbläsaren · 15 min · max 7 dygn. Samtliga åtta strategier körs med samma policy. Kräver faktiskt insamlad data och 96 sammanhängande analysperioder.</div><div class="labfields">'+field("start","Start","datetime-local")+field("end","Slut","datetime-local")+field("initial_cash","Startkapital SEK","number",".01")+field("allocation_pct","Allokering per instrument %")+field("fee_bps","Avgift per affär (bps)")+field("spread_bps","Total spread (bps)")+'</div><div class="labcoins">'+this.entities().filter(id=>this.coinId(id)).map(id=>'<label><input type="checkbox" data-lab-coin="'+MI_ESC(this.coinId(id))+'" '+(l.coins.includes(this.coinId(id))?"checked":"")+' '+(this.labBusy?"disabled":"")+'>'+MI_ESC(this.label(id))+'</label>').join("")+'</div><div class="historycontrols"><button data-lab-run '+(this.labBusy?"disabled":"")+'>'+(this.labBusy?"Körning pågår…":"Kör backtest")+'</button><select data-lab-report '+(this.labBusy?"disabled":"")+'><option value="">Sparade rapporter ('+this.labReports.length+')</option>'+this.labReports.map(x=>'<option value="'+MI_ESC(x.id)+'">'+MI_ESC(this.localTime(x.saved_at))+' · '+MI_ESC(x.id.slice(0,8))+'</option>').join("")+'</select></div>'+(this.labError?'<p class="down">'+MI_ESC(this.labError)+'</p>':"")+(r?'<div class="muted">Run '+MI_ESC(this.labResult.id)+' · '+MI_ESC(this.localTime(r.start))+' – '+MI_ESC(this.localTime(r.end))+' · startkapital '+fmt(r.policy.initial_cash," SEK")+'</div><div class="labtable"><table><thead><tr><th>Strategi</th><th>Kapital</th><th>Avkastning</th><th>Drawdown</th><th>Affärer</th><th>Win rate</th><th>Täckning</th></tr></thead><tbody>'+sorted.map(s=>'<tr><td><button data-lab-strategy="'+MI_ESC(s.strategy)+'" class="'+(s.strategy===selected?.strategy?"active":"")+'">'+MI_ESC(names[s.strategy]||s.strategy)+'</button></td><td>'+fmt(s.final.equity," kr")+'</td><td class="'+(Number(s.final.return_pct)>0?"up":Number(s.final.return_pct)<0?"down":"muted")+'">'+fmt(s.final.return_pct," %")+'</td><td>'+fmt(s.max_drawdown_pct," %")+'</td><td>'+s.trades.length+'</td><td>'+fmt(s.win_rate_pct," %")+'</td><td>'+fmt(Number(s.valuation_coverage)*100," %")+'</td></tr>').join("")+'</tbody></table></div>'+(selected?'<h3>'+MI_ESC(names[selected.strategy]||selected.strategy)+'</h3>'+this.labChart(selected)+'<div class="kv"><span>Avgifter / Realiserat resultat</span><span>'+fmt(selected.final.fees_paid," kr")+' / '+fmt(selected.final.realized_pnl," kr")+'</span></div><div class="kv"><span>Utgångna signaler / väntande vid slut</span><span>'+selected.expired+' / '+selected.pending_at_end+'</span></div><h3>Affärer</h3>'+(!selected.trades.length?'<div class="muted">Inga utförda affärer. Kontrollera uppvärmning och tillgänglig data.</div>':selected.trades.slice(-100).reverse().map(t=>'<div class="kv"><span>'+MI_ESC(this.localTime(t.execution.executed_at))+' · '+MI_ESC(t.execution.instrument)+' · '+MI_ESC(t.execution.action)+'</span><span>'+fmt(t.execution.gross," kr")+'</span></div>').join("")):""):'<p class="muted">Välj period och kör ett test. Resultatet sparas separat från Championship.</p>')+'</div>';
  }
  chartTool(key,label,paths){
    return '<button class="chart-tool '+(this.chartPanel===key?"active":"")+'" data-chart-panel="'+key+'" title="'+MI_ESC(label)+'" aria-label="'+MI_ESC(label)+'" aria-expanded="'+(this.chartPanel===key)+'"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true">'+paths+'</svg></button>';
  }
  supportPanel(key,title,sub,body){
    return '<section class="support-panel"><div class="support-heading"><strong>'+title+'</strong><button class="chart-tool" data-chart-panel="'+key+'" aria-label="Stäng '+MI_ESC(title)+'" title="Stäng">×</button></div><div class="muted">'+sub+'</div><div class="support-content">'+body+'</div></section>';
  }
  render(){
    if(!this.config||!this._hass)return;
    const es=this.visibleEntities(),id=this.selectionAllowed(this.selected,es)?this.selected:es[0],value=this.displayValue(id),a=this.history,first=a[0]?.v,last=a.at(-1)?.v,change=a.length>1&&first!==0?Math.round((last/first-1)*10000)/100:null;
    const diag=this._hass.states[this.config.diagnostic_entity||"sensor.marketinsights_crypto_last_collection"],d=diag?.attributes||{},online=this.entities().some(e=>this.number(e)!==null);
    const selectedAttrs=this._hass.states[id]?.attributes||{},isCrypto=this.category(id)==="Crypto",poll=selectedAttrs.interval_minutes??(isCrypto?d.interval_minutes:null);
    const section=(key,title,sub,body)=>'<details data-section="'+key+'" '+(this.open.has(key)?"open":"")+'><summary><span>'+title+'</span><small>'+sub+'</small></summary><div class="details">'+body+'</div></details>';
    const marketView=["Overview","Crypto","Stocks","Indices","Commodities"].includes(this.tab);
    if(marketView||this.tab==="Signals")this.lastSessionSignature=this.sessionSignature();
    const analysisMarkup=["Overview","Crypto","Stocks"].includes(this.tab)?'<div class="lower">'+section("analysis","Technical analysis",MI_ESC(this.label(id)),this.technical(id))+'</div>':"";
    const detailMarkup=marketView&&this.detailOpen&&id&&id===this.selected?`<div class="desktop ${this.chartPanel?"with-support":""}"><div class="panel"><div class="line"><div><div class="eyebrow">${MI_ESC(this.label(id))} / ${MI_ESC(this.displayUnit(id))}</div><div class="price">${value===null?"—":this.priceText(id,value)} <span class="muted">${MI_ESC(this.displayUnit(id))}</span></div></div><div class="${change===null?"muted":change>=0?"up":"down"}">${change===null?"—":(change>=0?"+":"")+MI_NUM(change)+" %"}<div class="muted">Observerad period: ${a.length>1?this.spanLabel(a.at(-1).t-a[0].t):"—"}</div></div><div class="chart-tools"><button class="chart-tool" data-detail-close title="Stäng graf" aria-label="Stäng graf">×</button>${this.chartTool("market","Market watchlist",'<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="2" cy="6" r=".5"/><circle cx="2" cy="12" r=".5"/><circle cx="2" cy="18" r=".5"/>')}${this.chartTool("diagnostics","Backend & diagnostics",'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>')}</div></div>
      <div class="ranges">${[[24,"24H"],[168,"7D"],[720,"30D"],[8760,"1Y"]].map(([h,l])=>'<button data-range="'+h+'" class="'+(this.period===h?"active":"")+'">'+l+'</button>').join("")}</div>${this.chartTimeControls()}${this.coinId(id)?'<div class="historycontrols"><button data-history-mode="local" class="'+(!this.external?"active":"")+'">Local</button><button data-history-mode="external" class="'+(this.external?"active":"")+'">On-demand</button>'+(this.external?'<label>Från <input type="date" data-start value="'+MI_ESC(this.customStart)+'"></label><label>Till (00 UTC) <input type="date" data-end value="'+MI_ESC(this.customEnd)+'"></label><button data-fetch-history>Hämta</button>':"")+'</div>':""}${this.chart()}<div class="muted" style="margin-top:8px">${MI_ESC(this.historySource)} · ${a.length} visade punkter${MI_ESC(this.historyCoverageText())} · inga syntetiska kurspunkter</div></div>
      <div class="side" ${this.chartPanel?"":"hidden"}>${this.chartPanel==="market"?this.supportPanel("market","Market watchlist",es.length+" instrument",es.map(e=>'<div class="kv"><span>'+MI_ESC(this.label(e))+'</span><span>'+(this.displayValue(e)===null?"—":this.priceText(e,this.displayValue(e))+" "+MI_ESC(this.displayUnit(e)))+'</span></div>').join("")):""}
      ${this.chartPanel==="diagnostics"?this.supportPanel("diagnostics","Backend & diagnostics",poll!=null?MI_ESC(poll)+" min":"", [...(isCrypto?[["Senaste kryptoinsamling",diag?.state&&!["unknown","unavailable"].includes(diag.state)?this.localTime(diag.state):"—"],["Mottagna kurser",d.received_quotes??"—"],["Nya databasposter",d.inserted_rows??"—"]]:[]),["Pollingintervall",poll!=null?poll+" min":"—"],["Vald datakälla",this.providerName(id)],["Provider status",this._hass.states[id]?.attributes.provider_status??"—"],["Market status",this.marketStatus(id)],["Kursens tidsstämpel",this.localTime(this._hass.states[id]?.attributes.observed_at)],["Källentitet",selectedAttrs.source_entity??"—"],["HA state updated",this.localTime(selectedAttrs.source_state_updated_at)],["Mottagen",this.localTime(this._hass.states[id]?.attributes.received_at)],["Kursens ålder vid mottagandet",this.quoteAge(id)]].map(([k,v])=>'<div class="kv"><span>'+MI_ESC(k)+'</span><span>'+MI_ESC(v)+'</span></div>').join("")):""}
      </div></div>${analysisMarkup}`:"";

    const editing=this.shadowRoot.activeElement;
    const editKey=editing?.matches?.("[data-watch-query]")?"[data-watch-query]":editing?.matches?.("[data-lab]")?`[data-lab="${editing.dataset.lab}"]`:null;
    const selection=editKey?[editing.selectionStart,editing.selectionEnd]:null;
    const oldTrack=this.shadowRoot.querySelector(".tickertrack");
    const oldAnimation=oldTrack?.getAnimations?.()[0];
    const tickerTime=oldAnimation?.currentTime??this.tickerTime??0;
    this.tickerTime=tickerTime;
    this.shadowRoot.innerHTML=`<style>
      :host{display:block;color:#e9f1fc;font-family:var(--primary-font-family,system-ui,sans-serif);--mi-accent:#48dcb6}
      ha-card{background:radial-gradient(ellipse at 92% 0%,#153d43 0%,transparent 42%),linear-gradient(145deg,#111b2b,#080f19 75%);border:1px solid #293a4c;border-radius:22px;overflow:hidden;padding:18px;box-shadow:0 12px 30px #0003;color:inherit}
      *{box-sizing:border-box} .head,.line,.axis,.toolbar{display:flex;align-items:center;justify-content:space-between;gap:8px}.brand{font-size:21px;font-weight:850;letter-spacing:-.7px}.accent{color:var(--mi-accent)}.eyebrow{font-size:10px;letter-spacing:1.6px;color:#8da2ba;text-transform:uppercase}.status{font-size:11px;white-space:nowrap;color:#aab8ca}.dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#73849a;margin-right:6px}.live{background:#48dcb6;box-shadow:0 0 12px #48dcb6}.panel{background:#152132aa;border:1px solid #2a394d;border-radius:15px;margin-top:12px;padding:13px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:7px}.asset{background:#172536;border:1px solid #2b3a4e;border-radius:11px;padding:10px;text-align:left;color:inherit;cursor:pointer;min-width:0}.asset.active{border-color:#48dcb6;background:#153b3e}.asset strong{display:block;font-size:17px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.asset small,.muted,.axis,summary small{color:#91a5bd;font-size:11px}.price{font-weight:800;font-size:clamp(24px,6vw,36px);letter-spacing:-1px;font-variant-numeric:tabular-nums}.up{color:#48dcb6}.down{color:#fa778a}.ranges{display:flex;gap:5px;margin:12px 0}.ranges button{border:1px solid #304358;background:transparent;color:#9badc4;border-radius:7px;padding:6px 10px;cursor:pointer}.ranges button.active{background:#48dcb6;color:#08201b;border-color:#48dcb6;font-weight:700}.chart{width:100%;display:block}.axis{gap:4px;flex-wrap:wrap;font-size:10px}.empty{height:110px;display:grid;place-items:center;color:#91a5bd;text-align:center}.foot{margin-top:13px;display:flex;justify-content:space-between;gap:8px;font-size:10px;color:#8398b1}details{margin-top:8px;background:#131f2e;border:1px solid #26374b;border-radius:12px}summary{cursor:pointer;padding:12px;font-weight:650;font-size:13px}summary small{float:right;font-weight:400}.details{padding:0 12px 12px}.kv{display:flex;justify-content:space-between;gap:12px;padding:6px 0;border-bottom:1px solid #ffffff0b;font-size:12px}.kv span:first-child{color:#91a5bd}button:focus-visible,summary:focus-visible{outline:2px solid #48dcb6;outline-offset:2px}@media(max-width:380px){ha-card{padding:12px}.brand{font-size:18px}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
      :host{container-type:inline-size;width:100%;min-width:0}.desktop{display:grid;grid-template-columns:minmax(0,2.25fr) minmax(0,1fr);gap:14px;align-items:start}.desktop>.panel{min-width:0}.side{min-width:0;margin-top:12px}.side details:first-child{margin-top:0}.lower{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.grid{grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px}.asset{padding:14px}.asset strong{font-size:clamp(17px,2.3cqw,26px);margin:5px 0}.trend{font-size:13px;font-weight:650;font-variant-numeric:tabular-nums}.chart{min-height:220px}.brand{font-size:25px}.panel{padding:16px}@container (max-width:760px){.desktop,.lower{grid-template-columns:1fr;gap:0}.grid{grid-template-columns:repeat(auto-fit,minmax(120px,1fr))}.chart{min-height:120px}.brand{font-size:20px}}
      .fxbar{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 4px}.fxchip{display:flex;align-items:center;gap:8px;font:inherit;font-size:11px;color:#b9c9dc;background:#172536;border:1px solid #304358;border-radius:20px;padding:7px 10px;cursor:pointer;white-space:nowrap}.fxchip strong{color:#e9f1fc;font-variant-numeric:tabular-nums}.fxchip.active,.fxchip:hover{border-color:#48dcb6}.globalbar{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:5px;margin:12px 0}.indexchip{background:#172536;border:1px solid #293a4c;border-radius:8px;color:inherit;padding:7px;display:grid;gap:3px;text-align:left;cursor:pointer;min-width:0;font-size:11px}.indexchip strong{font-size:14px;font-variant-numeric:tabular-nums}.indexchip small{color:#91a5bd;font-size:9px}.indexchip:hover{border-color:#48dcb6}.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0}.tabs button{background:#172536;border:1px solid #293a4c;color:#aab8ca;padding:9px 13px;border-radius:8px;cursor:pointer;font-weight:650}.tabs button.active{background:#48dcb6;color:#08201b;border-color:#48dcb6}.overview{margin-top:14px}.usd{display:block;color:#aab8ca;margin-top:3px}.rowmeta{display:block;color:#91a5bd;font-size:10px;margin-top:3px}.workspace{min-height:180px}.brandmark{width:34px;height:34px;object-fit:contain;margin-right:8px;vertical-align:middle;border-radius:22%;overflow:hidden}.asset-label{display:flex;align-items:center;gap:6px}.coin-icon{display:inline-grid;place-items:center;position:relative;width:24px;height:24px;border-radius:50%;background:#293a4c;color:#aab8ca;font-size:8px;vertical-align:middle;flex:none}.coin-icon img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;border-radius:50%;background:#172536}.tickeritem .coin-icon{width:16px;height:16px;margin-right:4px}[hidden]{display:none!important}.signalbadge{display:inline-block;font-size:10px;font-weight:800;border:1px solid currentColor;border-radius:4px;padding:2px 6px;margin-top:5px}.signalgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
      .discovery-add{font:inherit;background:#172536;border:1px solid #48dcb6;color:#48dcb6;border-radius:6px;padding:5px 9px;cursor:pointer}.discovery-add:disabled{opacity:.5;cursor:default}.headerstatus{display:flex;align-items:center;justify-content:flex-end;gap:12px;flex-wrap:wrap}.statuschips{display:flex;flex-wrap:wrap;gap:5px}.statuschip{font:inherit;font-size:11px;color:#b9c9dc;background:#192b3c;border:1px solid #293a4c;border-radius:20px;padding:5px 9px;white-space:nowrap;cursor:pointer}.statuschip:hover{border-color:#48dcb6}@container(max-width:760px){.head{flex-wrap:wrap}.headerstatus{justify-content:flex-start;gap:8px}}.historycontrols{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:10px 0;color:#91a5bd;font-size:12px}.historycontrols button,.historycontrols input,.historycontrols select{background:#172536;border:1px solid #304358;color:#e9f1fc;border-radius:7px;padding:6px;color-scheme:dark}.historycontrols button.active{background:#48dcb6;color:#08201b}.chartwrap{position:relative}.chart{cursor:crosshair}.chart-gap-legend{font-size:11px;margin-top:5px;line-height:1.5}.chart-gap-outside{color:#91a5bd}.chart-gap-warning{color:#eab86a}.chart-time-controls{margin:4px 0 8px}.charttip{position:absolute;z-index:3;pointer-events:none;background:#0a1422;border:1px solid #40576b;border-radius:8px;color:#e9f1fc;padding:8px 10px;font-size:12px;white-space:normal;overflow-wrap:anywhere;max-width:100%;box-shadow:0 4px 12px #0005}.desktop:not(.with-support){grid-template-columns:minmax(0,1fr)}.desktop.with-support{grid-template-columns:minmax(0,2.25fr) minmax(0,1fr)}.chart-tools{display:flex;gap:6px;flex-shrink:0;align-items:center}.chart-tool{display:inline-grid;place-items:center;width:34px;height:34px;border:1px solid #304358;background:#172536;color:#aab8ca;border-radius:8px;cursor:pointer;font-size:20px;line-height:1}.chart-tool svg{width:18px;height:18px}.chart-tool.active{background:#48dcb6;color:#08201b;border-color:#48dcb6}.support-panel{background:#131f2e;border:1px solid #26374b;border-radius:12px;padding:12px}.support-heading{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px;margin-bottom:8px}.support-content{margin-top:8px}@container(max-width:760px){.desktop.with-support{grid-template-columns:1fr}.chart-tools{gap:4px}}.trend-duration{font-weight:400;white-space:nowrap;color:#91a5bd;font-size:11px}.labfields{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin:14px 0}.labfields label{display:grid;gap:5px;color:#91a5bd;font-size:12px}.lab input,.lab select,.lab button{background:#172536;border:1px solid #304358;color:#e9f1fc;border-radius:7px;padding:8px;color-scheme:dark;min-width:0}.lab input[type=checkbox]{accent-color:#48dcb6}.labcoins{display:flex;flex-wrap:wrap;gap:14px;font-size:13px}.lab button.active,.lab button[data-lab-run]{background:#48dcb6;color:#08201b}.lab button:disabled{opacity:.5}.labtable{overflow-x:auto;margin-top:12px}.labtable table{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}.labtable th,.labtable td{padding:9px;text-align:right;border-bottom:1px solid #ffffff0b}.labtable th:first-child,.labtable td:first-child{text-align:left}.lab h3{font-size:15px}.asset{position:relative}.asset.compact{display:flex;flex-direction:column;padding:10px;gap:2px}.asset.compact strong{margin:2px 0;font-size:clamp(17px,2.3cqw,26px)}.asset.compact .sparkline{height:32px;margin-top:auto;padding-top:4px}.asset.compact .sparkempty{height:32px;margin-top:auto;line-height:32px}.sparkline{display:block;width:100%;height:42px;margin-top:5px}.sparkempty{display:block;font-size:10px;color:#91a5bd;height:34px;line-height:34px}.desktop[hidden]{display:none!important}.tickerbar{display:flex;align-items:center;gap:8px;margin:12px 0;background:#0a1422;border:1px solid #293a4c;border-radius:8px;padding:6px 8px}.tickerclip{flex:1;min-width:0;overflow:hidden}.tickertrack{display:flex;width:max-content;animation:miTicker 75s linear infinite;will-change:transform}.tickersegment{display:flex;gap:26px;padding-right:26px;align-items:center;white-space:nowrap}.tickeritem{font-size:12px;color:#b9c9dc}.tickeritem strong{color:#e9f1fc}.tickertrack.paused,.tickerbar:hover .tickertrack,.tickerbar:focus-within .tickertrack{animation-play-state:paused}.tickerbar button{background:#192637;border:1px solid #304358;border-radius:5px;color:#b9c9dc;cursor:pointer}@keyframes miTicker{to{transform:translateX(-50%)}}@media(prefers-reduced-motion:reduce){.tickertrack{animation:none}.tickerclip{overflow-x:auto}}.currency-switch{display:flex;gap:3px}.currency-switch button{background:#192637;border:1px solid #304358;color:#b9c9dc;border-radius:6px;padding:5px 8px;cursor:pointer;font-size:12px}.currency-switch button.active{background:#48dcb6;color:#08201b}.overview-toggle{display:block;color:#91a5bd;font-size:12px;margin:6px 0 12px}.analysis-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:10px}.analysis-grid.hybrid{grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr))}.analysis-pane{min-width:0;padding:12px;border:1px solid #293a4c;border-radius:10px;background:#132333}.analysis-state{font-size:13px;font-weight:750;margin:8px 0}.analysis-warm{color:#eab86a}.analysis-progress{height:6px;border-radius:5px;background:#304358;overflow:hidden;margin:6px 0}.analysis-progress span{display:block;height:100%;background:currentColor}.analysis-subheading{margin-top:14px}.analysis-diagnostics{margin-top:12px}.analysis-pane .kv{gap:8px}.analysis-pane .kv>span:last-child{text-align:right;overflow-wrap:anywhere}.lower>details:only-child{grid-column:1/-1}.lower>details[data-section="analysis"]:has(.analysis-grid.hybrid){grid-column:1/-1}.champ-scroll{overflow-x:auto;margin-top:10px}.champ-table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:13px;white-space:nowrap}.champ-table th,.champ-table td{padding:10px 8px;border-bottom:1px solid #293a4c;text-align:right}.champ-table th{color:#91a5bd;font-size:10px;letter-spacing:.5px;font-weight:600}.champ-table th small{display:block;font-size:9px;letter-spacing:0;font-weight:400}.champ-table th:nth-child(2),.champ-table td:nth-child(2){text-align:left}.champ-table td.champ-rank{text-align:center;font-size:19px;font-weight:800}.champ-table td.champ-leader{color:#eab86a}.champ-driver{border:0;background:transparent;color:inherit;font:inherit;font-weight:650;cursor:pointer;text-align:left;padding:3px 0}.champ-driver:hover{text-decoration:underline}.champ-driver:focus-visible{outline:2px solid #48dcb6}.champ-return,.champ-equity{font-weight:750}.champ-selected{background:#1b3944}.champ-detail{margin-top:12px;padding:12px;border:1px solid #304358;border-radius:10px}@container(max-width:600px){.champ-table{font-size:12px}.champ-table th,.champ-table td{padding:8px 5px}}.signalgrid{grid-template-columns:repeat(auto-fit,minmax(min(100%,285px),1fr));gap:8px;align-items:start}.signal-compact{padding:10px;min-width:0}.signal-heading{display:flex;align-items:center;justify-content:space-between;gap:8px}.signal-heading .signalbadge{margin:0}.signal-meta{font-size:11px;margin-top:3px}.signal-counts{display:flex;gap:8px;flex-wrap:wrap;font-size:10px;font-weight:700;margin:7px 0}.monitoring-note{display:grid;gap:2px;margin:5px 0;overflow-wrap:anywhere}.monitoring-status{font-size:10px;line-height:1.35}.signal-common{font-size:11px;margin:6px 0;padding:5px 7px;background:#172536;border-radius:5px;overflow-wrap:anywhere}.signal-strategies{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,120px),1fr));gap:3px 8px}.signal-row{display:grid;grid-template-columns:minmax(0,1fr) auto;align-content:start;gap:2px 5px;padding:4px 0;border-bottom:1px solid #293a4c;font-size:11px}.signal-row>span:first-child{text-transform:capitalize;overflow-wrap:anywhere}.signal-row>span:nth-child(2){font-weight:700;font-size:10px}.signal-reason{grid-column:1/-1;color:#91a5bd;font-size:10px;overflow-wrap:anywhere}.focus-toolbar{display:flex;align-items:center;gap:6px 12px;flex-wrap:wrap;margin:8px 0 4px}.focus-control{display:flex;align-items:center;gap:6px;flex-wrap:wrap;min-width:0}.focus-label{font-size:10px;font-weight:650;color:#91a5bd;white-space:nowrap;letter-spacing:.4px}.focus-label>span{color:#48dcb6}.focus-toolbar .ranges{margin:0;gap:3px;flex-wrap:wrap}.focus-toolbar .ranges button,.focus-info-button{font:inherit;font-size:12px;line-height:1.2;padding:4px 7px;border-radius:6px;min-height:26px}.focus-info-button{margin-left:auto;background:transparent;color:#91a5bd;border:1px solid #304358;cursor:pointer}.focus-info-button[aria-expanded=true]{color:#48dcb6;border-color:#48dcb6}.focus-help{padding:5px 0;line-height:1.5}.focus-help[hidden]{display:none!important}.focus-flag{font-size:15px;vertical-align:baseline}.champ-catchup{padding:9px 10px;margin:6px 0;border:1px solid #304358;border-radius:8px}.champ-catchup .line{flex-wrap:wrap}.champ-catchup strong{font-size:12px}.focus-groups{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:8px;align-items:start}.focus-market{min-width:0;background:#152132aa;border:1px solid #2a394d;border-radius:12px;overflow:hidden}.focus-heading{display:flex;align-items:center;gap:4px;padding:8px}.focus-heading button{font:inherit;color:inherit;background:transparent;border:0;cursor:pointer}.focus-expand{display:flex;align-items:center;gap:6px;flex:1;min-width:0;text-align:left}.focus-expand>span:first-child{font-size:13px;font-weight:700}.focus-expand small{flex:1;text-align:right;font-size:10px;color:#91a5bd}.focus-expand:disabled{cursor:default}.focus-pin{font-size:18px!important;color:#91a5bd!important}.focus-pin.active{color:#eab86a!important}.focus-source{padding:0 10px 6px;font-size:10px;overflow-wrap:anywhere}.focus-body{padding:0 10px 10px}.focus-body>.muted{margin:0 0 7px}.focus-score{display:block;font-size:10px!important;margin-top:3px;color:#91a5bd}.focus-highlight{color:#eab86a!important;font-weight:700}.equity-chart{width:100%;display:block;min-height:130px}.curve-legend{display:flex;flex-wrap:wrap;gap:5px;margin:6px 0}.curve-legend button{background:#172536;border:1px solid #304358;border-radius:6px;color:#b9c9dc;padding:5px 7px;font:inherit;font-size:11px;cursor:pointer}.curve-legend button[aria-pressed=false]{opacity:.45}.curve-legend i{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--curve-color);margin-right:5px}.curve-legend small{color:#91a5bd}
      /* b21-dev4: compact market groups, one evidence model, searchable watchlist. */
      .focus-groups{grid-template-columns:minmax(0,1fr);gap:8px}
      .focus-detail{grid-column:1/-1;min-width:0}
      .focus-detail .desktop>.panel,.focus-detail .desktop>.side{margin-top:0}
      .focus-help+.focus-detail{margin-top:8px}
      .focus-market{min-width:0}
      .focus-heading{padding:9px 10px;align-items:center}
      .focus-expand{gap:6px;min-width:0;padding:0}
      .focus-expand>span:first-child{min-width:0;overflow-wrap:anywhere}
      .focus-expand small{min-width:0;line-height:1.35;overflow-wrap:anywhere}
      .focus-pin{flex:none;padding:1px 5px}
      .focus-source{padding:0 10px 6px;font-size:10px;overflow-wrap:anywhere}.focus-body{padding:0 8px 8px}
      .focus-body>.muted{margin:0 2px 6px;font-size:10px;line-height:1.35;overflow-wrap:anywhere}
      .focus-body .focus-assets{grid-template-columns:repeat(auto-fit,minmax(min(100%,170px),1fr));gap:6px;align-items:stretch}
      .focus-assets>.asset{width:100%;min-width:0;padding:9px;gap:4px}
      .focus-assets>.asset:focus-visible,.focus-heading button:focus-visible,.watch-panel button:focus-visible,.watch-panel input:focus-visible{outline:2px solid #48dcb6;outline-offset:2px}
      .focus-assets>.asset strong{font-size:clamp(17px,1.65cqw,23px);line-height:1.2;margin:0;font-variant-numeric:tabular-nums}
      .asset-label{min-width:0;font-weight:650}
      .asset-label>span:last-child{overflow-wrap:anywhere}
      .asset-quote{display:flex;align-items:baseline;gap:5px;flex-wrap:wrap;width:100%;min-width:0}
      .asset-quote strong{min-width:0}
      .asset-quote small{white-space:nowrap}
      .asset-secondary{line-height:1.15}
      .asset-secondary .usd{margin:0}
      .focus-assets>.asset .sparkline,.focus-assets>.asset .sparkempty{width:100%;height:34px;margin-top:auto;padding-top:3px}
      .asset-details{display:flex;justify-content:space-between;align-items:center;gap:4px 8px;flex-wrap:wrap;width:100%;line-height:1.3}
      .asset-details .trend{font-size:11px;white-space:normal}
      .comparison-table th:first-child,.comparison-table td:first-child{text-align:left}.comparison-table th:nth-child(2),.comparison-table td:nth-child(2){text-align:right}.comparison-table th,.comparison-table td{white-space:nowrap}.fx-source{font-size:10px}
      .asset-source{font-size:10px;line-height:1.3;width:100%;overflow-wrap:anywhere}
      .asset-extra{display:flex;align-items:center;gap:3px 6px;flex-wrap:wrap;width:100%;justify-content:space-between}
      .asset-extra .focus-score,.asset-extra .rowmeta,.asset-extra .signalbadge{margin:0}
      /* Only current combined BUY/SELL badges: never recolour price trends or unavailable signals. */
      .signalbadge.up{background:#32d583;border-color:#32d583;color:#09251a}
      .signalbadge.down{background:#f05b60;border-color:#f05b60;color:#28090c}
      .session-pill{display:inline-flex!important;align-items:center;gap:4px;font-size:9px!important;line-height:1.2;white-space:normal;overflow-wrap:anywhere;font-weight:650}
      .session-dot{width:6px;height:6px;border-radius:50%;background:currentColor;flex:none}
      .session-open{color:#48dcb6!important}.session-extended{color:#eab86a!important}.session-closed{color:#91a5bd!important}.session-unknown{color:#eab86a!important}
      @container(min-width:640px){.focus-groups{grid-template-columns:repeat(2,minmax(0,1fr))}.focus-market.focus-pair,.focus-market.focus-wide{grid-column:1/-1}}
      @container(min-width:1050px){.focus-groups{grid-template-columns:repeat(3,minmax(0,1fr))}.focus-market.focus-pair,.focus-market.focus-wide{grid-column:span 2}.focus-market.focus-full{grid-column:1/-1}}
      @container(min-width:1440px){.focus-groups{grid-template-columns:repeat(4,minmax(0,1fr))}.focus-market.focus-full{grid-column:1/-1}}
      @container(min-width:1050px){.focus-assets>.asset .sparkline,.focus-assets>.asset .sparkempty{height:35px}}
      @container(min-width:1050px){
        .focus-market.focus-single .asset{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);align-content:start;column-gap:8px;row-gap:5px}
        .focus-market.focus-single .asset-label{grid-column:1/-1}
        .focus-market.focus-single .asset-quote{grid-column:1;grid-row:2;align-self:center}
        .focus-market.focus-single .asset-secondary{grid-column:1;grid-row:3}
        .focus-market.focus-single .sparkline,.focus-market.focus-single .sparkempty{grid-column:2;grid-row:2/span 2;align-self:center;margin:0;height:35px}
        .focus-market.focus-single .asset-details,.focus-market.focus-single .asset-extra,.focus-market.focus-single .asset-source{grid-column:1/-1}
        .focus-market.focus-single .sparkempty{height:auto;line-height:1.35;white-space:normal;text-align:right}
      }
      .watch-panel{margin-top:12px;padding:14px;min-width:0}
      .watch-header{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:12px}
      .watch-header h3{margin:0 0 3px;font-size:18px}
      .watch-panel button{font:inherit;font-size:12px;line-height:1.3;border-radius:8px;background:#172536;border:1px solid #304358;color:#e9f1fc;cursor:pointer;padding:7px 10px;min-height:32px}
      .watch-panel button:disabled{opacity:.55;cursor:default}
      .watch-type-picker{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:8px}
      .watch-panel .watch-type{text-align:left;padding:10px 12px;display:flex;flex-direction:column;gap:3px;min-width:0}
      .watch-type strong{font-size:14px;overflow-wrap:anywhere}
      .watch-type small{font-size:10px;color:#91a5bd;overflow-wrap:anywhere}
      .watch-panel .watch-type.active{border-color:#48dcb6;background:#153b3e;color:#b9fae9;box-shadow:inset 0 0 0 1px #48dcb645}
      .watch-capacity{display:flex;align-items:center;justify-content:space-between;margin:9px 0 12px;gap:8px;flex-wrap:wrap;padding:9px 11px;background:#111b2b;border:1px solid #293a4c;border-radius:9px;font-size:12px;color:#91a5bd}
      .watch-capacity>div{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
      .watch-capacity strong{color:#e9f1fc;font-size:15px;font-variant-numeric:tabular-nums}
      .watch-capacity .watch-full{color:#eab86a}
      .watch-columns{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;align-items:start}
      @container(min-width:820px){.watch-columns{grid-template-columns:repeat(2,minmax(0,1fr))}}
      .watch-section{border:1px solid #293a4c;border-radius:10px;padding:11px;background:#111b2b55;min-width:0}
      .watch-section-title{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;margin:0 0 8px}
      .watch-section-title strong{font-size:13px;font-weight:700}
      .watch-section-title small,.watch-search-label{font-size:11px;color:#91a5bd;overflow-wrap:anywhere}
      .watch-search{display:flex;gap:7px;margin:5px 0 12px;align-items:stretch}
      .watch-search input{flex:1;min-width:0;width:100%;font:inherit;font-size:14px;color:#e9f1fc;background:#172536;border:1px solid #3a526a;border-radius:8px;padding:9px 10px;min-height:38px;color-scheme:dark}
      .watch-panel .watch-search button{min-width:65px;background:#48dcb6;color:#08201b;border-color:#48dcb6;font-weight:750}
      .watch-row{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 0;border-top:1px solid #293a4c;min-width:0}
      .watch-instrument{display:flex;flex-direction:column;min-width:0;gap:2px}
      .watch-instrument strong{font-size:13px;color:#e9f1fc;overflow-wrap:anywhere}
      .watch-instrument span{font-size:12px;overflow-wrap:anywhere}
      .watch-instrument small{font-size:10px;color:#91a5bd;overflow-wrap:anywhere}
      .watch-actions{display:flex;flex-wrap:wrap;justify-content:flex-end;align-items:center;gap:5px 9px;flex-shrink:0}
      .watch-actions .overview-toggle{margin:0;white-space:nowrap;font-size:11px;display:flex;align-items:center;gap:4px;color:#b9c9dc}
      .watch-panel .watch-add{color:#48dcb6;border-color:#367b70;flex:none;white-space:nowrap}
      .watch-panel .watch-remove{color:#f4a1ad;font-size:11px;padding:5px 8px;min-height:28px}
      .watch-empty{margin:8px 0;font-size:12px;color:#91a5bd}
      .watch-message{padding:8px 10px;margin:6px 0 10px;border:1px solid #304358;border-radius:8px;font-size:12px;overflow-wrap:anywhere}
      .watch-error{color:#fba9b5;border-color:#74404b}.watch-success{color:#48dcb6;border-color:#31695f}
      @container(max-width:400px){.watch-actions{flex-direction:column;align-items:flex-end}.watch-section{padding:8px}.watch-panel{padding:10px}.watch-row{gap:5px}.focus-heading{padding:7px}.watch-panel .watch-type{padding:8px}.watch-type strong{font-size:12px}}
 .statusdot{display:inline-flex;align-items:center;gap:5px;border:0;background:transparent;color:inherit;font:inherit;font-size:11px;padding:6px;cursor:pointer}.statusdot:focus-visible,.status-details button:focus-visible{outline:2px solid #48dcb6;outline-offset:2px}.statusdot[aria-expanded=true]{text-decoration:underline}.head{position:relative}.status-details{position:absolute;z-index:20;top:calc(100% + 6px);right:0;width:min(680px,100%);max-height:min(65vh,480px);overflow-y:auto;overscroll-behavior:contain;box-shadow:0 12px 30px #0009;background:#152536;border:1px solid #304358;border-radius:8px;padding:10px;font-size:12px}.status-details button{font:inherit;color:inherit;background:#172536;border:1px solid #304358;border-radius:6px;padding:5px;cursor:pointer}.status-detail-row{display:flex;flex-wrap:wrap;gap:4px 10px;padding:5px 0;border-bottom:1px solid #304358;overflow-wrap:anywhere}.status-detail-row span{color:#91a5bd}
</style><ha-card>
      <div class="head"><div><div class="brand"><img class="brandmark" src="/market_insights/brand.png" alt="MI">MARKET<span class="accent">INSIGHTS</span></div><div class="eyebrow">Market intelligence · Simulation only</div></div><div class="headerstatus">${this.currencyButtons()}${this.overview()}<div class="status"><i class="dot ${online?"live":""}"></i>${online?"DATA ONLINE":"NO DATA"}</div></div></div>
      ${this.fxBar()}
      ${this.globalBar()}
       ${this.ticker()}
      ${this.navigation()}
      
      <div class="workspace" ${marketView?"":"hidden"}>
      ${marketView?this.marketFocus(es,id,detailMarkup):""}
      ${marketView&&!detailMarkup?analysisMarkup:""}</div>
      ${this.tab==="Signals"?'<div class="signalgrid">'+this.signalCenter()+'</div>':""}
      ${this.tab==="Championship"?this.championshipWorkspace():""}
      ${this.tab==="Backtesting"?this.labWorkspace():""}
      ${this.tab==="Watchlist"?this.watchWorkspace():""}
      ${this.tab==="Discovery"?this.discoveryWorkspace():""}
      ${this.tab==="System"?this.providerWorkspace()+this.indexSettings()+this.fxSettings():""}
       ${this.tab==="System"?'<div class="panel"><div class="eyebrow">SYSTEM CONTROL CENTER</div>'+[["Crypto collection",this.localTime(diag?.state)],["Received quotes",d.received_quotes],["Inserted rows",d.inserted_rows],["Polling interval",d.interval_minutes==null?null:d.interval_minutes+" min"],["Preseason",this.preseason()?.state],["Replay quotes",this.preseason()?.attributes?.quote_count],["Championship run",this.preseason()?.attributes?.run_id],["Calculated through",this.localTime(this.preseason()?.attributes?.as_of)],["Catch-up target",this.localTime(this.preseason()?.attributes?.target_as_of)],["Calculation (ms)",this.preseason()?.attributes?.calculation_ms],["Receipt mode",this.preseason()?.attributes?.receipt_mode],["Receipt rows read",this.preseason()?.attributes?.receipt_rows_read],["Archived periods",this.preseason()?.attributes?.archived_periods],["Official season","Disabled"]].map(([k,v])=>'<div class="kv"><span>'+MI_ESC(k)+'</span><span>'+MI_ESC(v??"—")+'</span></div>').join("")+'</div>':""}
      <div class="foot"><span>MARKETINSIGHTS / PREMIUM</span><span>${MI_VERSION}</span></div></ha-card>`;
    this.shadowRoot.querySelectorAll("[data-lab]").forEach(el=>{el.oninput=()=>{this.lab[el.dataset.lab]=el.value;};});
    this.shadowRoot.querySelectorAll("[data-lab-coin]").forEach(el=>el.onchange=()=>{const c=el.dataset.labCoin;this.lab.coins=el.checked?[...new Set([...this.lab.coins,c])]:this.lab.coins.filter(x=>x!==c);});
    const runLab=this.shadowRoot.querySelector("[data-lab-run]");if(runLab)runLab.onclick=()=>this.runLab();
    const report=this.shadowRoot.querySelector("[data-lab-report]");if(report)report.onchange=()=>this.loadLab(report.value);
    this.shadowRoot.querySelectorAll("[data-lab-strategy]").forEach(el=>el.onclick=()=>{this.labStrategy=el.dataset.labStrategy;this.render();});
    this.shadowRoot.querySelectorAll("[data-watch-type]").forEach(b=>b.onclick=()=>this.setWatchType(b.dataset.watchType));
    const watchRefresh=this.shadowRoot.querySelector("[data-watch-refresh]");if(watchRefresh)watchRefresh.onclick=()=>this.loadWatchlist();
    this.shadowRoot.querySelectorAll("[data-discovery-type]").forEach(b=>b.onclick=()=>{this.discoveryType=b.dataset.discoveryType;this.discovery=null;this.loadDiscovery();});
    const dr=this.shadowRoot.querySelector("[data-discovery-refresh]");if(dr)dr.onclick=()=>this.loadDiscovery();
    const ds=this.shadowRoot.querySelector("[data-discovery-sort]");if(ds)ds.onchange=()=>{this.discoverySort=ds.value;this.render();};
    this.shadowRoot.querySelectorAll("[data-discovery-add]").forEach(b=>b.onclick=()=>this.addDiscovery(b.dataset.discoveryAdd));
    const ws=this.shadowRoot.querySelector("[data-watch-search]");
    const wq=this.shadowRoot.querySelector("[data-watch-query]");if(wq){wq.oninput=()=>{this.watchQuery=wq.value;if(ws)ws.disabled=this.watchBusy||!this.watchQueryValid();if(this.watchSearched!==null&&this.watchQuery.trim()!==this.watchSearched){this.watchSearched=null;this.watchResults=[];this.render();}};wq.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();this.searchWatch();}};}
    if(ws)ws.onclick=()=>this.searchWatch();
    this.shadowRoot.querySelectorAll("[data-watch-action]").forEach(b=>b.onclick=()=>this.changeWatch(b.dataset.watchAction,b.dataset.watchId));
    const closeDetail=this.shadowRoot.querySelector("[data-detail-close]");if(closeDetail)closeDetail.onclick=()=>{this.detailOpen=false;this.chartPanel=null;this.request++;this.render();};
    const newTrack=this.shadowRoot.querySelector(".tickertrack");
    const newAnimation=newTrack?.getAnimations?.()[0];
    if(newAnimation&&typeof tickerTime==="number")newAnimation.currentTime=tickerTime;
    else if(newTrack&&typeof tickerTime==="number")newTrack.style.animationDelay="-"+(tickerTime%75000)+"ms";
    const pauseTicker=this.shadowRoot.querySelector("[data-ticker-pause]");if(pauseTicker)pauseTicker.onclick=()=>{this.tickerPaused=!this.tickerPaused;newTrack?.classList.toggle("paused",this.tickerPaused);pauseTicker.textContent=this.tickerPaused?"▶":"Ⅱ";pauseTicker.setAttribute("aria-label",this.tickerPaused?"Starta ticker":"Pausa ticker");};
    this.shadowRoot.querySelectorAll("[data-overview-coin]").forEach(b=>b.onchange=()=>this.toggleOverview(b.dataset.overviewCoin));
    if(editKey){const replacement=this.shadowRoot.querySelector(editKey);if(replacement&&!replacement.disabled){replacement.focus({preventScroll:true});if(selection[0]!=null&&selection[1]!=null)replacement.setSelectionRange(selection[0],selection[1]);}}
    this.shadowRoot.querySelectorAll(".coin-icon img").forEach(img=>{const hide=()=>{img.hidden=true;};img.onerror=hide;if(img.complete&&!img.naturalWidth)hide();});
    this.bindChartHover();
    this.shadowRoot.querySelectorAll("[data-chart-time]").forEach(b=>b.onclick=()=>this.setChartTime(b.dataset.chartTime));
    this.shadowRoot.querySelectorAll("[data-chart-panel]").forEach(b=>b.onclick=()=>{this.chartPanel=this.chartPanel===b.dataset.chartPanel?null:b.dataset.chartPanel;this.render();});
    this.shadowRoot.querySelectorAll("[data-history-mode]").forEach(b=>b.onclick=()=>{this.external=b.dataset.historyMode==="external";this.history=[];this.historyKey="";this.request++;this.loadHistory(true);this.render();});
    this.shadowRoot.querySelectorAll("[data-currency]").forEach(b=>b.onclick=()=>this.setCurrency(b.dataset.currency));
    const start=this.shadowRoot.querySelector("[data-start]"),end=this.shadowRoot.querySelector("[data-end]");
    if(start)start.onchange=()=>{this.customStart=start.value;};if(end)end.onchange=()=>{this.customEnd=end.value;};
    const fetchButton=this.shadowRoot.querySelector("[data-fetch-history]");if(fetchButton)fetchButton.onclick=()=>this.externalHistory();
    this.shadowRoot.querySelectorAll("[data-index-pref]").forEach(b=>b.onchange=()=>this.changeIndexPref(b.dataset.indexId,b.dataset.indexPref,b.checked));
    this.shadowRoot.querySelectorAll("[data-fx-open]").forEach(b=>b.onclick=()=>this.openFx(b.dataset.fxOpen));
    this.shadowRoot.querySelectorAll("[data-fx-pref]").forEach(b=>b.onchange=()=>this.changeFxPref(b.dataset.fxPref,b.checked));
    this.shadowRoot.querySelectorAll("[data-index-open]").forEach(b=>b.onclick=()=>{const id=b.dataset.indexOpen;this.switchTab("Indices");this.choose(id);});
    this.shadowRoot.querySelectorAll("[data-status-detail]").forEach(b=>b.onclick=()=>{this.statusDetail=this.statusDetail===b.dataset.statusDetail?null:b.dataset.statusDetail;this.render();});
    const statusClose=this.shadowRoot.querySelector("[data-status-close]");if(statusClose)statusClose.onclick=()=>{this.statusDetail=null;this.render();};
    this.shadowRoot.querySelectorAll("[data-status-navigate]").forEach(b=>b.onclick=()=>{this.statusDetail=null;this.switchTab(b.dataset.statusNavigate);});
    this.shadowRoot.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>this.switchTab(b.dataset.tab));
    this.shadowRoot.querySelectorAll("[data-champ-strategy]").forEach(b=>b.onclick=()=>{const id=b.dataset.champStrategy;this.champStrategy=this.champStrategy===id?null:id;this.tradeRequest++;this.tradeLoading=false;this.tradePages=[];this.tradeKey="";this.tradeCursor=null;this.tradeError="";if(this.champStrategy)this.loadChampTrades();else this.render();});
    this.shadowRoot.querySelectorAll("[data-champ]").forEach(b=>b.onclick=()=>{this.champPeriod=b.dataset.champ;this.tradeRequest++;this.tradeLoading=false;this.tradePages=[];this.tradeKey="";this.tradeCursor=null;this.tradeError="";this.loadChampCurve();if(this.champStrategy)this.loadChampTrades();this.render();});
    this.shadowRoot.querySelectorAll("[data-curve-strategy]").forEach(b=>b.onclick=()=>{const id=b.dataset.curveStrategy;if(this.curveHidden.has(id))this.curveHidden.delete(id);else this.curveHidden.add(id);this.render();});
    const tradeMore=this.shadowRoot.querySelector("[data-trades-more]");if(tradeMore)tradeMore.onclick=()=>this.loadChampTrades(true);
    const tradeReload=this.shadowRoot.querySelector("[data-trades-reload]");if(tradeReload)tradeReload.onclick=()=>this.loadChampTrades(false);
    const curveAll=this.shadowRoot.querySelector("[data-curve-all]");if(curveAll)curveAll.onclick=()=>{this.curveHidden.clear();this.render();};
    const curveRefresh=this.shadowRoot.querySelector("[data-curve-refresh]");if(curveRefresh)curveRefresh.onclick=()=>{this.loadChampCurve(true);this.render();};
    this.shadowRoot.querySelectorAll("[data-stock-focus]").forEach(b=>b.onclick=()=>{this.stockFocusMode=b.dataset.stockFocus;try{localStorage.setItem("marketinsights.stockFocus",this.stockFocusMode);}catch(e){}this.render();});
    this.shadowRoot.querySelectorAll("[data-market-mode]").forEach(b=>b.onclick=()=>this.setMarketMode(b.dataset.marketMode));
    this.shadowRoot.querySelectorAll("[data-market-pin]").forEach(b=>b.onclick=()=>this.toggleMarketPin(b.dataset.marketPin));
    this.shadowRoot.querySelectorAll("[data-market-toggle]").forEach(b=>b.onclick=()=>this.toggleMarketSection(b.dataset.marketToggle,b.dataset.expanded!=="true"));
    const marketInfo=this.shadowRoot.querySelector("[data-market-info]");if(marketInfo)marketInfo.onclick=()=>{if(this.open.has("market-focus-info"))this.open.delete("market-focus-info");else this.open.add("market-focus-info");this.render();};
    const resetMarket=this.shadowRoot.querySelector("[data-market-reset]");if(resetMarket)resetMarket.onclick=()=>{this.marketManual={};this.saveMarketFocus();this.render();};
    this.shadowRoot.querySelectorAll("[data-entity]").forEach(b=>b.onclick=()=>this.choose(b.dataset.entity));
    this.shadowRoot.querySelectorAll("[data-range]").forEach(b=>b.onclick=()=>this.range(Number(b.dataset.range)));
    this.shadowRoot.querySelectorAll("details").forEach(d=>d.ontoggle=()=>{if(d.open)this.open.add(d.dataset.section);else this.open.delete(d.dataset.section);});
  }
}
if(!customElements.get("market-insights-card"))customElements.define("market-insights-card",MarketInsightsCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="market-insights-card"))window.customCards.push({type:"market-insights-card",name:"MarketInsights Premium",description:"Market prices, real history and collection diagnostics"});
