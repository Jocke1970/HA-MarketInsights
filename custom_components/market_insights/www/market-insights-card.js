/* MarketInsights Premium — 2026.12.0b6 */
const MI_VERSION = "2026.12.0b6";
const MI_DEFAULTS = ["btc","eth","sol","xrp","ada","aapl","msft","nvda","tsla","usd_sek","eur_sek"].map(s=>"sensor.marketinsights_"+s+"_price");
const MI_ESC = v => String(v ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const MI_NUM = (v, digits=2) => Number(v).toLocaleString("sv-SE",{maximumFractionDigits:digits});
class MarketInsightsCard extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this.period=24;this.selected=null;this.history=[];this.request=0;this.historyKey="";this.error="";this.loading=false;this.open=new Set(["market","diagnostics","strategy","analysis"]);this.trends={};this.trendKey="";this.trendRequest=0; }
  setConfig(config){this.config={...config};this.historyKey="";this.trendKey="";this.trendRequest++;this.trends={};this.selected=null;this.render();}
  set hass(hass){this._hass=hass;if(!this.config)return;const entities=this.entities();if(!entities.includes(this.selected)){this.selected=entities[0]||null;this.history=[];this.historyKey="";this.request++;}this.render();this.loadHistory();this.loadTrends();}
  getCardSize(){return 7;}
  getGridOptions(){return {columns:12,min_columns:6,rows:"auto"};}
  static getStubConfig(){return {type:"custom:market-insights-card"};}
  entities(){if(!this._hass)return [];const explicit=this.config?.entities;if(Array.isArray(explicit))return explicit.map(e=>typeof e==="string"?e:e.entity).filter(e=>this._hass.states[e]);return [...new Set([...MI_DEFAULTS,...Object.keys(this._hass.states).filter(e=>/^sensor\.market_?insights_.*_price$/.test(e))])].filter(e=>this._hass.states[e]);}
  number(id){const s=this._hass?.states[id]?.state;return s!==undefined&&s!==""&&Number.isFinite(Number(s))?Number(s):null;}
  label(id){return (this._hass?.states[id]?.attributes.friendly_name||id||"").replace(/^MarketInsights\s*/i,"").replace(/\sprice$/i,"");}
  unit(id){return this._hass?.states[id]?.attributes.unit_of_measurement||"";}
  async loadHistory(force=false){
    if(!this.selected||!this._hass)return;
    const id=this.selected, hours=this.period, stamp=this._hass.states[id]?.attributes.received_at||this._hass.states[id]?.last_updated;
    const key=[id,hours,stamp].join("|");if(!force&&key===this.historyKey)return;
    this.historyKey=key;const request=++this.request;this.loading=true;this.error="";this.render();
    try{
      const end=new Date(),start=new Date(end.getTime()-hours*3600000);
      const path="history/period/"+encodeURIComponent(start.toISOString())+"?filter_entity_id="+encodeURIComponent(id)+"&end_time="+encodeURIComponent(end.toISOString())+"&minimal_response&no_attributes";
      const result=await this._hass.callApi("GET",path);
      if(request!==this.request)return;
      this.history=(result?.[0]||[]).flatMap(s=>{const t=Date.parse(s.last_changed||s.last_updated),v=Number(s.state);return s.state!==""&&Number.isFinite(t)&&Number.isFinite(v)?[{t,v}]:[];}).sort((a,b)=>a.t-b.t);
    }catch(e){if(request!==this.request)return;this.history=[];this.error="Historik kunde inte hämtas från HA Recorder.";}
    finally{if(request===this.request){this.loading=false;this.render();}}
  }
  choose(id){if(id===this.selected)return;this.selected=id;this.history=[];this.historyKey="";this.loadHistory(true);this.render();}
  range(h){if(h===this.period)return;this.period=h;this.history=[];this.historyKey="";this.loadHistory(true);this.loadTrends();this.render();}
  async loadTrends(){
    const ids=this.entities(),hours=this.period;if(!ids.length)return;
    const key=JSON.stringify([hours,ids.map(id=>[id,this._hass.states[id]?.attributes.received_at||this._hass.states[id]?.last_updated])]);
    if(key===this.trendKey)return;this.trendKey=key;const request=++this.trendRequest;this.trends={};this.render();
    try{const end=new Date(),start=new Date(end.getTime()-hours*3600000);
      const path="history/period/"+encodeURIComponent(start.toISOString())+"?filter_entity_id="+encodeURIComponent(ids.join(","))+"&end_time="+encodeURIComponent(end.toISOString())+"&minimal_response&no_attributes";
      const result=await this._hass.callApi("GET",path);if(request!==this.trendRequest)return;
      for(const rows of result||[]){const id=rows[0]?.entity_id;if(!ids.includes(id))continue;const points=rows.map(s=>({t:Date.parse(s.last_changed||s.last_updated),v:Number(s.state)})).filter(s=>Number.isFinite(s.t)&&Number.isFinite(s.v)&&s.v>0).sort((a,b)=>a.t-b.t);if(points.length>1&&this.number(id)!==null)this.trends[id]=(points.at(-1).v/points[0].v-1)*100;}
    }catch(e){if(request!==this.trendRequest)return;this.trends={};}finally{if(request===this.trendRequest)this.render();}
  }
  trend(id){const v=this.trends[id];if(!Number.isFinite(v))return '<span class="trend muted">—</span>';return '<span class="trend '+(v>0?'up':v<0?'down':'muted')+'">'+(v>0?'↗ +':v<0?'↘ ':'→ ')+MI_NUM(v)+' %</span>';}
  chart(){
    const a=this.history;if(a.length<2)return '<div class="empty">'+(this.loading?"Hämtar historik…":MI_ESC(this.error||"Inväntar minst två historiska kursvärden"))+'</div>';
    const vals=a.map(p=>p.v),lo=Math.min(...vals),hi=Math.max(...vals),span=hi-lo||Math.max(Math.abs(hi)*.001,.001),t0=a[0].t,dt=a.at(-1).t-t0||1;
    const xy=a.map(p=>[12+596*(p.t-t0)/dt,155-138*(p.v-lo)/span]);
    const line=xy.map(p=>p.join(",")).join(" "),area="12,165 "+line+" "+xy.at(-1)[0]+",165";
    const color=a.at(-1).v>=a[0].v?"#48dcb6":"#fa778a";
    return '<svg class="chart" viewBox="0 0 620 180" role="img" aria-label="Historisk kursgraf"><defs><linearGradient id="miGrad" x1="0" x2="0" y1="0" y2="1"><stop stop-color="'+color+'" stop-opacity=".28"/><stop offset="1" stop-color="'+color+'" stop-opacity="0"/></linearGradient></defs>'+[25,60,95,130,165].map(y=>'<line x1="12" x2="608" y1="'+y+'" y2="'+y+'" stroke="#ffffff" opacity=".07" stroke-dasharray="4 5"/>').join("")+'<polygon points="'+area+'" fill="url(#miGrad)"/><polyline points="'+line+'" fill="none" stroke="'+color+'" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg><div class="axis"><span>'+MI_ESC(new Date(t0).toLocaleString("sv-SE",{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}))+'</span><span>'+MI_NUM(lo)+' – '+MI_NUM(hi)+' '+MI_ESC(this.unit(this.selected))+'</span><span>'+MI_ESC(new Date(a.at(-1).t).toLocaleString("sv-SE",{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}))+'</span></div>';
  }
  preseason(){
    const s=this._hass.states[this.config.preseason_entity||"sensor.marketinsights_preseason"];
    return s&&!["unknown","unavailable","error"].includes(s.state)?s:null;
  }
  championship(){
    const s=this.preseason(),a=s?.attributes||{},rows=a.standings||[];
    if(!rows.length)return '<div class="muted">'+MI_ESC(s?.state||"Inväntar backend")+' · Preseason simulation</div>';
    const names={combined:"Combined Strategy",rsi:"RSI Trader",macd:"MACD Trader",momentum:"Momentum Trader",trend:"Trend Trader",buy_hold:"Buy & Hold",random:"Random Trader",cash_only:"Cash Only"};
    return '<div class="eyebrow">RECORDED REPLAY · '+MI_ESC(a.as_of||"")+'</div>'+rows.map(r=>'<div class="kv"><span>'+MI_ESC(r.rank??"—")+' · '+MI_ESC(names[r.strategy]||r.strategy)+'</span><span class="'+(r.return_pct>0?"up":r.return_pct<0?"down":"muted")+'">'+(r.return_pct==null?"—":MI_NUM(r.return_pct)+" %")+' · '+(r.equity==null?"—":MI_NUM(r.equity)+" kr")+'</span></div>').join("");
  }
  technical(id){
    const symbol=this.label(id).toUpperCase(),keys={BTC:"bitcoin",ETH:"ethereum",SOL:"solana",XRP:"ripple",ADA:"cardano"};
    const data=this.preseason()?.attributes?.analysis?.["crypto:"+keys[symbol]];
    if(!data)return '<div class="muted">Analys saknas för valt instrument.</div>';
    const indicators=data.indicators||{};
    const rows=[["Status",data.status],["Observationer",data.observations+" / "+data.required_observations],["Market Score",data.market_score],["Risk Score",data.risk_score],["RSI 14",indicators.rsi14],["EMA 20",indicators.ema20],["EMA 50",indicators.ema50],["MACD",indicators.macd?.histogram]];
    return rows.map(([k,v])=>'<div class="kv"><span>'+MI_ESC(k)+'</span><span>'+MI_ESC(v==null?"—":typeof v==="number"?MI_NUM(v):v)+'</span></div>').join("")+'<div class="eyebrow" style="margin-top:12px">SIMULATED SIGNALS</div>'+(data.signals||[]).map(s=>'<div class="kv"><span title="'+MI_ESC(s.reason)+'">'+MI_ESC(s.strategy)+'</span><span class="'+(s.action==="buy"?"up":s.action==="sell"?"down":"muted")+'">'+MI_ESC(s.action.toUpperCase())+'</span></div>').join("");
  }
  render(){
    if(!this.config||!this._hass)return;
    const es=this.entities(),id=this.selected||es[0],value=this.number(id),a=this.history,first=a[0]?.v,last=a.at(-1)?.v,change=a.length>1&&first!==0?(last/first-1)*100:null;
    const diag=this._hass.states[this.config.diagnostic_entity||"sensor.marketinsights_crypto_last_collection"],d=diag?.attributes||{},online=es.some(e=>this.number(e)!==null);
    const section=(key,title,sub,body)=>'<details data-section="'+key+'" '+(this.open.has(key)?"open":"")+'><summary><span>'+title+'</span><small>'+sub+'</small></summary><div class="details">'+body+'</div></details>';
    this.shadowRoot.innerHTML=`<style>
      :host{display:block;color:#e9f1fc;font-family:var(--primary-font-family,system-ui,sans-serif);--mi-accent:#48dcb6}
      ha-card{background:radial-gradient(ellipse at 92% 0%,#153d43 0%,transparent 42%),linear-gradient(145deg,#111b2b,#080f19 75%);border:1px solid #293a4c;border-radius:22px;overflow:hidden;padding:18px;box-shadow:0 12px 30px #0003;color:inherit}
      *{box-sizing:border-box} .head,.line,.axis,.toolbar{display:flex;align-items:center;justify-content:space-between;gap:8px}.brand{font-size:21px;font-weight:850;letter-spacing:-.7px}.accent{color:var(--mi-accent)}.eyebrow{font-size:10px;letter-spacing:1.6px;color:#8da2ba;text-transform:uppercase}.status{font-size:11px;white-space:nowrap;color:#aab8ca}.dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#73849a;margin-right:6px}.live{background:#48dcb6;box-shadow:0 0 12px #48dcb6}.panel{background:#152132aa;border:1px solid #2a394d;border-radius:15px;margin-top:12px;padding:13px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:7px}.asset{background:#172536;border:1px solid #2b3a4e;border-radius:11px;padding:10px;text-align:left;color:inherit;cursor:pointer;min-width:0}.asset.active{border-color:#48dcb6;background:#153b3e}.asset strong{display:block;font-size:17px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.asset small,.muted,.axis,summary small{color:#91a5bd;font-size:11px}.price{font-weight:800;font-size:clamp(24px,6vw,36px);letter-spacing:-1px;font-variant-numeric:tabular-nums}.up{color:#48dcb6}.down{color:#fa778a}.ranges{display:flex;gap:5px;margin:12px 0}.ranges button{border:1px solid #304358;background:transparent;color:#9badc4;border-radius:7px;padding:6px 10px;cursor:pointer}.ranges button.active{background:#48dcb6;color:#08201b;border-color:#48dcb6;font-weight:700}.chart{width:100%;display:block}.axis{gap:4px;flex-wrap:wrap;font-size:10px}.empty{height:110px;display:grid;place-items:center;color:#91a5bd;text-align:center}.foot{margin-top:13px;display:flex;justify-content:space-between;gap:8px;font-size:10px;color:#8398b1}details{margin-top:8px;background:#131f2e;border:1px solid #26374b;border-radius:12px}summary{cursor:pointer;padding:12px;font-weight:650;font-size:13px}summary small{float:right;font-weight:400}.details{padding:0 12px 12px}.kv{display:flex;justify-content:space-between;gap:12px;padding:6px 0;border-bottom:1px solid #ffffff0b;font-size:12px}.kv span:first-child{color:#91a5bd}button:focus-visible,summary:focus-visible{outline:2px solid #48dcb6;outline-offset:2px}@media(max-width:380px){ha-card{padding:12px}.brand{font-size:18px}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
      :host{container-type:inline-size;width:100%;min-width:0}.desktop{display:grid;grid-template-columns:minmax(0,2.25fr) minmax(0,1fr);gap:14px;align-items:start}.desktop>.panel{min-width:0}.side{min-width:0;margin-top:12px}.side details:first-child{margin-top:0}.lower{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.grid{grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px}.asset{padding:14px}.asset strong{font-size:clamp(17px,2.3cqw,26px);margin:5px 0}.trend{font-size:13px;font-weight:650;font-variant-numeric:tabular-nums}.chart{min-height:220px}.brand{font-size:25px}.panel{padding:16px}@container (max-width:760px){.desktop,.lower{grid-template-columns:1fr;gap:0}.grid{grid-template-columns:repeat(auto-fit,minmax(120px,1fr))}.chart{min-height:120px}.brand{font-size:20px}}
      </style><ha-card>
      <div class="head"><div><div class="brand">MARKET<span class="accent">INSIGHTS</span></div><div class="eyebrow">Market intelligence · Simulation only</div></div><div class="status"><i class="dot ${online?"live":""}"></i>${online?"DATA ONLINE":"NO DATA"}</div></div>
      <div class="panel"><div class="eyebrow" style="margin-bottom:9px">Market overview · ${this.period===24?"24H":this.period===168?"7D":this.period===720?"30D":"1Y"}</div><div class="grid">${es.map(e=>'<button class="asset '+(e===id?"active":"")+'" data-entity="'+MI_ESC(e)+'"><small>'+MI_ESC(this.label(e))+'</small><strong>'+(this.number(e)===null?"—":MI_NUM(this.number(e)))+'</strong><small>'+MI_ESC(this.unit(e))+'</small><div style="margin-top:7px">'+this.trend(e)+'</div></button>').join("")||'<div class="muted">Inga MarketInsights-prissensorer hittades.</div>'}</div></div>
      <div class="desktop"><div class="panel"><div class="line"><div><div class="eyebrow">${MI_ESC(this.label(id))} / ${MI_ESC(this.unit(id))}</div><div class="price">${value===null?"—":MI_NUM(value)} <span class="muted">${MI_ESC(this.unit(id))}</span></div></div><div class="${change===null?"muted":change>=0?"up":"down"}">${change===null?"—":(change>=0?"+":"")+MI_NUM(change)+" %"}<div class="muted">Historikperiod</div></div></div>
      <div class="ranges">${[[24,"24H"],[168,"7D"],[720,"30D"],[8760,"1Y"]].map(([h,l])=>'<button data-range="'+h+'" class="'+(this.period===h?"active":"")+'">'+l+'</button>').join("")}</div>${this.chart()}<div class="muted" style="margin-top:8px">HA Recorder · ${a.length} observationer · ingen interpolerad marknadsdata</div></div>
      <div class="side">${section("market","Market watchlist",es.length+" instrument",es.map(e=>'<div class="kv"><span>'+MI_ESC(this.label(e))+'</span><span>'+(this.number(e)===null?"Unavailable":MI_NUM(this.number(e))+" "+MI_ESC(this.unit(e)))+'</span></div>').join(""))}
      ${section("diagnostics","Backend & diagnostics",d.interval_minutes!==undefined?MI_ESC(d.interval_minutes)+" min":"", [["Senaste kryptoinsamling",diag?.state&&!["unknown","unavailable"].includes(diag.state)?new Date(diag.state).toLocaleString("sv-SE"):"—"],["Mottagna kurser",d.received_quotes??"—"],["Nya databasposter",d.inserted_rows??"—"],["Pollingintervall",d.interval_minutes!==undefined?d.interval_minutes+" min":"—"],["Vald datakälla",this._hass.states[id]?.attributes.source??"—"],["Kursens tidsstämpel",this._hass.states[id]?.attributes.observed_at??"—"]].map(([k,v])=>'<div class="kv"><span>'+MI_ESC(k)+'</span><span>'+MI_ESC(v)+'</span></div>').join(""))}
      </div></div><div class="lower">${section("strategy","Strategy Championship","PRESEASON",this.championship())}
      ${section("analysis","Technical analysis",MI_ESC(this.label(id)),this.technical(id))}
      </div><div class="foot"><span>MARKETINSIGHTS / PREMIUM</span><span>${MI_VERSION}</span></div></ha-card>`;
    this.shadowRoot.querySelectorAll("[data-entity]").forEach(b=>b.onclick=()=>this.choose(b.dataset.entity));
    this.shadowRoot.querySelectorAll("[data-range]").forEach(b=>b.onclick=()=>this.range(Number(b.dataset.range)));
    this.shadowRoot.querySelectorAll("details").forEach(d=>d.ontoggle=()=>{if(d.open)this.open.add(d.dataset.section);else this.open.delete(d.dataset.section);});
  }
}
if(!customElements.get("market-insights-card"))customElements.define("market-insights-card",MarketInsightsCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="market-insights-card"))window.customCards.push({type:"market-insights-card",name:"MarketInsights Premium",description:"Market prices, real history and collection diagnostics"});
