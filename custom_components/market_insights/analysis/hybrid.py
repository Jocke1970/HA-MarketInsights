"""Optional daily supplement; never alters primary quotes or signals."""
from .daily_equity import assess_daily

def daily_supplement(symbol,adapter,now):
    try:
        snapshot=adapter.snapshot(symbol,now)
        result=assess_daily(snapshot["history"],now)
        result["source_entity"]=snapshot["quote"]["source_entity"]
        return result
    except (ValueError,TypeError,KeyError,AttributeError,ArithmeticError):
        return {"symbol":symbol,"source":"easy_stock","timeframe":"1d","currency":"USD",
                "status":"source_unavailable","trend":"unavailable","observations":0,
                "required_observations":50}
