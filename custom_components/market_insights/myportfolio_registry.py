"""Private instrument metadata for MyPortfolio, independent of all market universes."""
import re

SCHEMA=1
LIMIT=200
ID=re.compile(r'(?:crypto:[a-z0-9][a-z0-9_-]{0,119}|equity:[A-Z0-9]{4}:[A-Za-z0-9][A-Za-z0-9.\-]{0,39})\Z')
SYMBOL=re.compile(r'[A-Za-z0-9][A-Za-z0-9.\-]{0,39}\Z')
MIC=re.compile(r'[A-Z0-9]{4}\Z')
ISIN=re.compile(r'[A-Z]{2}[A-Z0-9]{9}[0-9]\Z')
FIELDS={'instrument_id','kind','symbol','name','currency','exchange_mic','isin','provider_symbol','source','active'}
SOURCES={'easy_stock','twelve_data','coingecko','ha_sensor','unassigned'}


def validate(row):
    if not isinstance(row,dict) or set(row)!=FIELDS:
        raise ValueError('Invalid instrument fields')
    r=dict(row)
    if not isinstance(r['instrument_id'],str) or not ID.fullmatch(r['instrument_id']):
        raise ValueError('Invalid instrument identity')
    kind=r['kind']
    if kind not in ('crypto','equity') or not r['instrument_id'].startswith(kind+':'):
        raise ValueError('Invalid instrument class')
    if not isinstance(r['symbol'],str) or not SYMBOL.fullmatch(r['symbol']):
        raise ValueError('Invalid instrument symbol')
    if not isinstance(r['name'],str) or not r['name'].strip() or len(r['name'])>120 or any(ord(c)<32 for c in r['name']):
        raise ValueError('Invalid instrument name')
    r['name']=r['name'].strip()
    if r['currency'] is not None and (not isinstance(r['currency'],str) or not re.fullmatch(r'[A-Z]{3}',r['currency'])):
        raise ValueError('Invalid currency')
    if r['exchange_mic'] is not None and (not isinstance(r['exchange_mic'],str) or not MIC.fullmatch(r['exchange_mic'])):
        raise ValueError('Invalid exchange')
    if kind=='crypto' and r['exchange_mic'] is not None:
        raise ValueError('Unexpected crypto exchange')
    if r['isin'] is not None and (not isinstance(r['isin'],str) or not ISIN.fullmatch(r['isin'])):
        raise ValueError('Invalid ISIN format')
    if r['provider_symbol'] is not None and (not isinstance(r['provider_symbol'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.\-=_^]{0,79}',r['provider_symbol'])):
        raise ValueError('Invalid provider symbol')
    if not isinstance(r['source'],str) or r['source'] not in SOURCES or type(r['active']) is not bool:
        raise ValueError('Invalid source or active state')
    if kind=='equity' and r['source']=='coingecko':
        raise ValueError('Invalid source for instrument')
    if kind=='crypto' and r['source'] in ('twelve_data','easy_stock'):
        raise ValueError('Invalid source for instrument')
    return r


def validate_snapshot(snapshot):
    if not isinstance(snapshot,dict) or set(snapshot)!={'schema','revision','instruments'} or type(snapshot['schema']) is not int or snapshot['schema']!=SCHEMA or type(snapshot['revision']) is not int or snapshot['revision']<0 or not isinstance(snapshot['instruments'],list) or len(snapshot['instruments'])>LIMIT:
        raise ValueError('Invalid stored instrument registry')
    rows=[validate(r) for r in snapshot['instruments']]
    if len({r['instrument_id'] for r in rows})!=len(rows):
        raise ValueError('Duplicate instrument identity')
    return {'schema':SCHEMA,'revision':snapshot['revision'],'instruments':sorted(rows,key=lambda x:x['instrument_id'])}


def apply_change(snapshot,request):
    current=validate_snapshot(snapshot)
    if not isinstance(request,dict) or set(request)!={'expected_revision','reviewed','instrument'} or type(request['expected_revision']) is not int or request['reviewed'] is not True:
        raise ValueError('Explicit review and revision required')
    if request['expected_revision']!=current['revision']:
        raise RuntimeError('Registry changed; reload and review')
    item=validate(request['instrument'])
    rows={r['instrument_id']:r for r in current['instruments']}
    old=rows.get(item['instrument_id'])
    if old==item:
        return current,False
    if old is None and len(rows)>=LIMIT:
        raise ValueError('Instrument limit reached')
    rows[item['instrument_id']]=item
    return {'schema':SCHEMA,'revision':current['revision']+1,'instruments':sorted(rows.values(),key=lambda x:x['instrument_id'])},True
