# Dynamic Market Focus — b18 G
The Overview and market tabs group the currently visible instruments by registry market ID. Auto prioritizes groups with fresh provider-reported open instruments, then extended sessions, unknown and closed/outside-session. Only groups entirely closed/outside collapse by default; unknown stays visible. Counts describe configured displayed instruments, not entire exchange status. Crypto uses continuous schedule when the displayed price is available. Freshness uses received timestamp and Easy Stock HA source update timestamp, never a manufactured trade time. Legacy raw flags only count with known source and fresh receipt; explicit unknown does not fall back.

Auto, Manual and All modes, pin-expanded markets, persistent manual expansion overrides and reset controls are local browser preferences. All expands every group; pinned groups stay expanded. Manual mode captures current expansion; explicit overrides survive status updates. Selected chart remains selected when group order changes; an automatically collapsed group stays expanded while its chart is selected unless explicitly collapsed. Existing visible entity and watchlist filtering, ticker, forex and index headers, history and Championship remain unchanged. Closed sections form a compact two-column layout where space permits. No authoritative calendar, session countdown, inferred holiday or lunch status; provider-only labels remain mandatory. HA browser validation remains pending.

## b20 UI
Market and stock controls share a compact wrapping toolbar. The reset icon retains its existing scope (manual market expansion overrides only; pins and mode unchanged). Information button reveals provider-only session and attention-score caveats. Flags are decorative; country names remain text. Expanded one/two-instrument groups can share a row, with larger groups full-width; tiles max 250px and left aligned. Narrow containers use a single group column. Mini-chart colour follows the visible observations; previous-close values retain their own colour. No changes to focus sorting, freshness, selection, pins or provider logic.


## b21 UI

The old 250px tile cap is removed. Market group grids respond to the card width
(1–4 columns), expanded multi-instrument groups span columns, and desktop
singleton groups place price and sparkline side by side. The group count and
every visible tile use the same normalized session evidence, including stale
or unavailable/unknown states and explicit pre/post-market or reported outside
session. No actual extended-hours quote data is added. Pin, Auto/Manual/All,
Stock Focus ranking, chart selection and source identities retain their roles.
See [dev4 UI notes](history-ui.md#b21-dev4--market-overview-and-watchlist).
