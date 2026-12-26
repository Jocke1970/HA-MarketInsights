"""Conservative Easy Stock bindings and read-only normalized observations."""
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import json
from zoneinfo import ZoneInfo

ZONES={'XNAS':'America/New_York','XNYS':'America/New_York','XNGS':'America/New_York',
       'XSTO':'Europe/Stockholm','XETR':'Europe/Berlin','XLON':'Europe/London'}

def fingerprint(instrument):
    return hashlib.sha256(json.dumps(instrument,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()

def valid_identity(instrument,candidate):
    """Matching is metadata evidence, never independent identity proof."""
    return (instrument['kind']=='equity' and instrument['active'] is True and instrument['source']=='easy_stock'
            and bool(instrument['provider_symbol']) and bool(instrument['currency'])
            and candidate['symbol_match']=='provider_symbol'
            and candidate['currency']['status']=='matches'
            and all(candidate[k]['status']!='conflict' for k in ('isin','exchange_mic','instrument_type')))

def valid_source(instrument,candidate):
    return valid_identity(instrument,candidate) and candidate['quote_status']=='fresh'

def price_text(raw):
    try:
        val=Decimal(str(raw))
        if not val.is_finite() or val<=0 or val.adjusted()>20 or val.adjusted()<-18: return None
        return format(val,'f')
    except (InvalidOperation,ValueError,TypeError):return None

def daily_history(instrument,coordinators,now):
    """Read existing cache only; no provider calls, synthetic points or intraday reconstruction."""
    symbol=instrument.get('provider_symbol');zone=ZONES.get(instrument.get('exchange_mic'))
    if not zone:return {'status':'exchange_timezone_unknown','points':[]}
    matches=[c for c in coordinators if getattr(c,'symbol',None)==symbol]
    if len(matches)!=1:return {'status':'ambiguous_cache' if matches else 'missing_cache','points':[]}
    c=matches[0];payload=getattr(c,'data',None);rows=getattr(c,'_history',None)
    if not getattr(c,'last_update_success',False) or not isinstance(payload,dict) or payload.get('currency')!=instrument['currency'] or not isinstance(rows,list) or len(rows)>2000:
        return {'status':'cache_unavailable','points':[]}
    today=now.astimezone(ZoneInfo(zone)).date();points={}
    try:
        for row in rows:
            if not isinstance(row,(list,tuple)) or len(row)!=2 or not isinstance(row[0],str):raise ValueError()
            day=date.fromisoformat(row[0]);price=price_text(row[1])
            if day.isoformat()!=row[0] or price is None:raise ValueError()
            if day>=today:continue
            if day in points and Decimal(points[day])!=Decimal(price):raise ValueError()
            points[day]=price
    except (ValueError,TypeError,ArithmeticError):return {'status':'invalid_cache','points':[]}
    return {'status':'available' if points else 'empty','source':'easy_stock_local_cache','currency':instrument['currency'],'identity_status':'user_confirmed_unverified',
            'timeframe':'1d','timezone':zone,'timestamp_kind':'exchange_date','adjustment_status':'unknown',
            'points':[{'date':d.isoformat(),'close':points[d]} for d in sorted(points)[-365:]]}
