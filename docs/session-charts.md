# b17 chart range and observed sessions
Local detail history filters actual source timestamps to requested bounds, excluding Recorder carry-in outside window. Intraday stock/index lines and area fills split at >90/>45 minute gaps, daily series are not split for weekend intervals. Crosshair remains on original timestamp axis. Local 24H labels use time; short multi-day charts include date and time. Crypto/FX mini charts remain 24h; stock/index mini charts query up to 7 days and display latest contiguous observed run, excluding explicitly closed stock observations. This is a conservative gap-based proxy, not an exchange calendar: lunch breaks, missing data and early closes can split a session; a single new observation is shown as insufficient rather than connecting it to yesterday. Index change remains provider previous-close change, stock trend refers to plotted run. No external provider requests or synthetic points. HA Recorder workload increases for market instruments; verify performance and visual behavior in HA. External/custom history untouched. No strategy changes.

## b21-dev2: reference trading-time detail axis

The detail chart has two presentation-only time axes. Calendar time retains
actual elapsed time between the first and last displayed observations.
Trading time is the default for the supported cash-equity/index market groups;
the preference is retained locally in the browser/card. The axis control
does not fetch data, modify observations, or alter the selected range.

Trading time is a **reference regular-session model**, not an exchange
calendar verified for the instrument or historical date. It uses weekday
windows in each market's IANA timezone; no holiday, early-close, trading-halt,
extended-hours, auction, futures or historical-calendar entitlement is inferred.
An off-reference gap is compressed to at most one nominal observation interval
while regular-reference elapsed time is retained. The model keeps unexplained
gaps at their reference-session duration and visibly breaks the line/area.
If either endpoint is more than one nominal interval from a regular window,
the cause is unknown, the gap remains uncompressed. Forex, commodities and
unmapped instruments have no reference-axis compression; crypto is continuous
calendar time. Gap labels describe observation evidence, not proof of outage or
closure. In particular a missing weekday may be a holiday.

Reference regular windows (local time, Monday-Friday):

| Group | Cash reference | Window(s) |
| --- | --- | --- |
| US | [Nasdaq US trading session](https://www.nasdaq.com/market-activity/stock-market-holiday-schedule) | 09:30–16:00 |
| SE | [Nasdaq Stockholm equities](https://www.nasdaq.com/european-market-activity/trading-hours) | 09:00–17:30 |
| DE | [Xetra core session](https://www.cashmarket.deutsche-boerse.com/cash-en/trading/trading-calendar-and-trading-hours) | 09:00–17:30 |
| JP | [TSE domestic stocks](https://www.jpx.co.jp/english/equities/trading/domestic/01.html) | 09:00–11:30, 12:30–15:30 |
| GB | [London Stock Exchange](https://www.londonstockexchange.com/en/resources/faqs/personal-investing) | 08:00–16:30 |
| HK | [HKEX continuous session](https://www.hkex.com.hk/Services/Trading-hours-and-Severe-Weather-Arrangements/Trading-Hours/Securities-Market) | 09:30–12:00, 13:00–16:00 |

These are presentation references for the configured market groups, not claims
that every index or individual feed follows the cash venue hours. Nasdaq
extended/global trading is explicitly not part of this reference.

Intraday gap detection uses 1.75 times the configured cadence (or requested
CoinGecko hourly/daily resolution, a request not a coverage guarantee).
For the SQLite last-per-UTC-hour projection, neighbouring occupied hour buckets
remain adjacent even if their actual timestamps differ by almost two hours.
Exchange-date daily closes count intervening weekdays, compress weekends in
Trading time and connect consecutive reference trading days only; unknown
missing weekdays break the series. Crypto/FX mini-charts also break longer
observation gaps; the market mini-chart session selection is unchanged.

The shaded grey marker denotes an off-reference interval; amber denotes
missing observations or unknown cause. The hover for a gap contains the real
two endpoints and elapsed duration, **no invented price**. In the compressed
view axis labels and crosshair refer to the same plotted real points.
The graph still spans only displayed observations rather than extrapolating
to the requested date boundaries. Coverage bounds and the selected period
remain distinct. No new historical data, provider calls, writes, analysis,
strategy or Championship changes. HA browser/runtime verification is required.
