"""Read supported Easy Stock crypto quotes without requesting provider updates."""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

# Explicit canonical identities: ticker matching alone is not enough to map an
# arbitrary asset. Extend this table only for known provider listings.
SYMBOLS = {
    'crypto:bitcoin': 'BTC-USD', 'crypto:ethereum': 'ETH-USD',
    'crypto:solana': 'SOL-USD', 'crypto:polyhedra-network': 'ZKJ-USD',
}
MAX_AGE = timedelta(minutes=45)


def select_quotes(rows, now):
    """Return only unambiguous, fresh, positive USD readings."""
    result = {}
    for instrument, symbol in SYMBOLS.items():
        matches = [r for r in rows if str(r.attributes.get('symbol', '')).upper() == symbol]
        if len(matches) != 1:
            continue
        state = matches[0]
        attrs = state.attributes
        unit = attrs.get('unit_of_measurement')
        if attrs.get('currency', unit) != 'USD' or unit not in (None, 'USD'):
            continue
        updated = state.last_updated
        if not updated or updated.utcoffset() is None or not timedelta(0) <= now - updated <= MAX_AGE:
            continue
        try:
            price = Decimal(str(state.state))
            if not price.is_finite() or not Decimal('1e-18') <= price < Decimal('1e20'):
                continue
        except (InvalidOperation, ValueError, TypeError):
            continue
        result[instrument] = {
            'status': 'observed', 'price': str(price), 'currency': 'USD',
            'source': 'easy_stock', 'source_entity': state.entity_id,
            'observed_at': updated.isoformat(), 'session': 'unknown',
            'timestamp_kind': 'ha_state_update_not_trade_time',
        }
    return result


def preferred_crypto_quotes(hass, now):
    """Only enabled entities registered by Easy Stock are eligible."""
    from homeassistant.helpers import entity_registry as er
    rows = []
    for item in er.async_get(hass).entities.values():
        if item.platform != 'easy_stock' or item.domain != 'sensor' or item.disabled_by is not None:
            continue
        state = hass.states.get(item.entity_id)
        if state is not None:
            rows.append(state)
    return select_quotes(rows, now)
