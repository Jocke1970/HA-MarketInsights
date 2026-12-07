"""Bounded NASDAQ USD equity watchlist, separate from crypto competition."""
import re
from .const import TWELVE_SYMBOLS
MAX_TWELVE=8
NASDAQ_MICS=frozenset(('XNAS','XNGS','XNGM','XNCM'))
SYMBOL=re.compile(r"[A-Z][A-Z0-9]{0,9}")
def valid_symbol(s):
    return isinstance(s,str) and SYMBOL.fullmatch(s) is not None
def normalize_stocks(rows):
    if not isinstance(rows,list) or len(rows)>MAX_TWELVE:
        raise ValueError("Invalid stock watchlist")
    result={}
    for row in rows:
        if not isinstance(row,dict):
            raise ValueError("Invalid stock")
        s,n=row.get("symbol"),row.get("name")
        mic=row.get("mic_code","XNAS")
        if mic not in NASDAQ_MICS or not valid_symbol(s) or s in TWELVE_SYMBOLS or s in result or not isinstance(n,str) or not 1<=len(n)<=120:
            raise ValueError("Invalid or duplicate stock")
        result[s]={"id":s,"symbol":s,"name":n,"type":"stock","mic_code":mic}
    return result
def configured_symbols(options):
    base=[s for s in options.get("twelve_symbols",list(TWELVE_SYMBOLS)) if s in TWELVE_SYMBOLS]
    return list(dict.fromkeys(base+list(normalize_stocks(options.get("stock_watchlist",[])))))
def active_symbols(options):
    return configured_symbols(options)[:MAX_TWELVE]

def within_budget(options):
    return len(configured_symbols(options))<=MAX_TWELVE

def stock_search_rows(payload):
    rows=payload.get("data",[]) if isinstance(payload,dict) else []
    if not isinstance(rows,list):
        return []
    result={}
    for row in rows[:100]:
        if not isinstance(row,dict):
            continue
        s,n=row.get("symbol"),row.get("instrument_name")
        if valid_symbol(s) and isinstance(n,str) and 1<=len(n)<=120 and row.get("mic_code") in NASDAQ_MICS and row.get("currency")=="USD" and row.get("instrument_type")=="Common Stock" and s not in TWELVE_SYMBOLS:
            result[s]={"id":s,"symbol":s,"name":n,"type":"stock","mic_code":row["mic_code"]}
    return list(result.values())[:20]
