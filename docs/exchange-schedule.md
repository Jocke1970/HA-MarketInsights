# Planned market hours

The group header shows a planned regular **equity exchange** session, separately
from the provider's instrument-level status and the age of its quote. US uses
NYSE (XNYS); it is not the VIX schedule. The other calendars are XSTO, XETR,
XLON, XTKS and XHKG. The schedule accounts for holidays, early closes, local
DST and exchange breaks. It does not reflect emergency closures, rule changes,
auctions, extended trading or every instrument. A calendar status is not a
provider-confirmed trading status.

UTC intervals are compiled from the Apache-2.0 licensed
[exchange_calendars](https://github.com/gerrymanoim/exchange_calendars)
version 4.13.4. The bundled snapshot is finite: 2026–2027. Outside that range,
or if no subsequent interval exists, the UI says the calendar is unavailable
and does not guess. Times are formatted using the Home Assistant timezone; the
countdown updates once per minute without requesting data. The existing Market
Focus information control explains the distinction on mobile and desktop.

To refresh, install `exchange-calendars==4.13.4` in an isolated environment,
run `python scripts/generate_exchange_calendar.py`, compare the output against
exchange notices, and update the constant and date bounds in the card together.
The installed integration has no dependency on this package. The calendars are
published ahead of time and can change, so review exchange notices when
preparing each release; never treat an unconfirmed exceptional session as fact.
