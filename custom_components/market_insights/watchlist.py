"""Validated watch-only instruments; never modify the championship universe."""
import re
MAX_WATCH = 20
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,119}")
def valid_id(value):
    return isinstance(value,str) and ID.fullmatch(value) is not None
def normalize(rows, core):
    if not isinstance(rows,list) or len(rows)>MAX_WATCH:
        raise ValueError("Invalid watchlist size")
    result={}
    for row in rows:
        if not isinstance(row,dict):
            raise ValueError("Invalid instrument")
        coin,symbol,name=(row.get(k) for k in ("id","symbol","name"))
        if not valid_id(coin) or coin in core or coin in result or not isinstance(symbol,str) or not 1<=len(symbol)<=32 or not isinstance(name,str) or not 1<=len(name)<=120:
            raise ValueError("Invalid or duplicate instrument")
        result[coin]={"id":coin,"symbol":symbol.upper(),"name":name}
    return result
