"""Read-only Easy Stock candidates. No name guesses or provider requests."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation


def clean(value,limit=120):
    return value.strip() if isinstance(value,str) and 0<len(value.strip())<=limit and all(ord(c)>=32 for c in value) else None


def candidates(instrument, rows, now):
    if now.utcoffset() is None: raise ValueError('Timezone required')
    # Provider identifier takes precedence: an exact base ticker is never accepted
    # as a substitute for an explicitly selected exchange-qualified symbol.
    requested=instrument.get('provider_symbol') or instrument['symbol']
    found=[]
    for row in rows:
        attrs=row.get('attributes') or {}
        symbol=clean(attrs.get('symbol'),80)
        if not symbol or symbol.casefold()!=requested.casefold(): continue
        unit=clean(attrs.get('unit_of_measurement'),12)
        currency=clean(attrs.get('currency'),12)
        if currency and unit and currency!=unit: quote_currency=None; currency_state='conflict'
        else:
            quote_currency=currency or unit
            currency_state=('unverified' if not instrument.get('currency') or not quote_currency else
                            'matches' if quote_currency==instrument['currency'] else 'conflict')
        def evidence(field,expected):
            value=clean(attrs.get(field),80)
            status='unverified' if not expected or not value else 'matches' if value.casefold()==expected.casefold() else 'conflict'
            return {'observed':value,'status':status}
        isin=evidence('isin',instrument.get('isin'))
        exchange=evidence('exchange_mic',instrument.get('exchange_mic'))
        kind=clean(attrs.get('instrument_type') or attrs.get('quote_type') or attrs.get('quoteType'),40)
        kind_state='unverified' if not kind else 'matches' if kind.casefold() in ('equity','stock','common stock') else 'conflict'
        updated=row.get('last_updated'); age=None
        if isinstance(updated,datetime) and updated.utcoffset() is not None:
            delta=(now-updated).total_seconds()
            if delta>=0: age=delta
        try:
            price=Decimal(str(row.get('state')))
            valid_price=price.is_finite() and price>0
        except (InvalidOperation,ValueError,TypeError): valid_price=False
        found.append({'entity_id':row['entity_id'],'symbol':symbol,'symbol_match':'provider_symbol' if instrument.get('provider_symbol') else 'base_symbol',
                      'currency':{'observed':quote_currency,'status':currency_state},'isin':isin,'exchange_mic':exchange,
                      'instrument_type':{'observed':kind,'status':kind_state},
                      'quote_status':'unavailable' if not valid_price else 'unknown_age' if age is None else 'fresh' if age<=2700 else 'stale',
                      'state_updated_at':updated.astimezone(timezone.utc).isoformat() if age is not None else None,
                      'timestamp_kind':'ha_state_update_not_trade_time','identity_status':'unverified',
                      'user_confirmation_required':True})
    found.sort(key=lambda x:x['entity_id'])
    return {'schema':1,'candidates':found,'ambiguous':len(found)>1,'auto_selection':False,
            'note':'Local metadata only; identity and provider listing are not verified.'}
