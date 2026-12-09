# b18 — HA acceptance checklist

Candidate: 2026.12.0b18. Upgrade via HACS prerelease after dev CI and beta publish verification. Do not promote main or activate Championship 2027 before acceptance.

## 0. Before upgrade
- [ ] Create a restorable HA backup including /config/market_insights/ and the HA storage containing MarketInsights config and discovery cache. Verify inclusion; use a consistent backup, not live copies of SQLite files during writes.
- [ ] Record b17 entity counts, active settings, collection interval, price ledger size and latest observation. Preserve credentials privately.
- [ ] Upgrade via HACS; full HA restart; hard-refresh browser; verify card footer b18 and no setup error. Do not delete databases or reset the competition to work around an error.
- [ ] Verify existing Crypto, US Stocks, Indices, Commodities and FX availability/currencies against b17. International equities remain disabled initially.

## A–D: priority acceptance
- [ ] A: Existing b17 reservations migrate without repeat provider requests. Legacy discarded results cannot be restored; allow next eligible scan to complete. Record result_day, result_status, freshness, attempts, timestamps and candidates. Restart after completed b18 scan; verify candidates and timestamps retained, no duplicate attempt. Test stale fallback on later scan naturally, without forcing errors or editing ledger.
- [ ] B: Read collection_diagnostics; verify runtime_start, poll_start/end, timestamps, duplicates, shared missing windows and retention. Absence of events predating b18 is expected. No interpolation or relaxed continuity.
- [ ] C: First startup may catch up at most 96 ticks per successful crypto collection. Verify catching_up / target_as_of, then active, coherent exact period standings and archives. In System record calculation_ms, receipt_mode, receipt_rows_read and quote_count after catch-up. Restart once after steady state: expect full audit then delta on normal polls (full may be valid after historical insert/mutation). Compare same committed archive before/after restart; verify no rewritten periods. Check HA responsiveness, CPU/RAM and data directory growth. No deliberate mutation of real database. Capture warnings/errors if any.
- [ ] D: Official readiness rules_valid true, correct five core coins (BTC ETH SOL XRP ADA), 15-minute polling, explicit activation and HA acceptance blockers remain. Watch-only coins excluded. Start 2027-01-01 00:00 CET / 2026-12-31 23:00 UTC. Data-ready-now is evidence only; current gap may block it. No official records created. Year-boundary rehearsal is offline CI, not an instruction to change HA clock.

## E–I: market functionality
- [ ] E: market_registry endpoint reports configured inventory, expected identities, currencies, no credentials. Unknown not closed.
- [ ] F: Start with one listing per market: VOLV-B.ST, SAP.DE, 7203.T. Configure these in Easy Stock first; confirm exact symbol/currency and local cache; opt in via MarketInsights options. Confirm native SEK/EUR/JPY even with global USD toggle, short Recorder and long daily charts, independent daily status. Add remaining six only after these pass. Exchange/type and corporate-action verification are still incomplete.
- [ ] G: Auto/Manual/All, pins, manually expanded groups and selected chart retained; stale or unknown session not assumed closed. Check narrow desktop/mobile, stock/crypto tabs, ticker, and headers.
- [ ] H: Focus/Original sorting, up/down moves, coarse score, profile label and missing features. Daily/sampled not compared across profiles. Verify stale/unavailable score hidden and hysteresis practical.
- [ ] I: Championship Day/Week/Month/Season curves, eight series, legend toggles, selected detail, gaps and missing valuation counts. Graph excludes current provisional cutoff until committed. Equity values match persisted marks, not necessarily latest provisional standings. Empty current day is valid; no fake curves. Win rate/pending/expired stats and cash-only line.

## Read-only diagnostics from Linux terminal
Use a long-lived HA access token locally; do not paste it or request headers into chat. Output may include entity IDs and local configuration; review before sharing.

```bash
HA_URL="http://homeassistant.local:8123"
read -rsp "Home Assistant-token: " TOKEN
echo
for endpoint in   "discovery?type=stock"   "collection_diagnostics"   "market_registry"   "championship_curve?period=day"; do
  printf '\n--- %s ---\n' "$endpoint"
  curl -fsS -H "Authorization: Bearer $TOKEN" "$HA_URL/api/market_insights/$endpoint" | python3 -m json.tool
done
unset TOKEN
```

Record timings in System before and after restart and after catch-up. On HA terminal if available, `du -h /config/market_insights/*` shows approximate database/cache sizes. Compare on subsequent days. No exact performance target has yet been established on Raspberry Pi.

## Release gate
- [ ] Dev CI green, beta verification/publish green, actual tag points to tested commit.
- [ ] HA runtime checks completed, remaining limitations documented and blocking defects resolved in a new beta version (never overwrite b18).
- [ ] Explicit approval before stable promotion and separately before official Championship activation.
