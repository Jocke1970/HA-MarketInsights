# b18 — Global Market Intelligence

Baseline: 2026.12.0b17, dev/beta commit 4b5f9b5705ece47925df559e3231cb43e4f310fd. Main remains untouched. Follow dev → green CI → beta → runtime verification → main. Target stable 2027.1.0 by year end; official championship 2027-01-01 Europe/Stockholm, UTC internally. No real orders.

## Runtime verification, 2026-12-09
- b17 footer; Crypto 7/7, Stocks 4/4, Indices 9/9, Commodities 8/8; commodity native units and ticker visible. Charts initially one observation; long history and details unverified.
- Stock Discovery 2026-12-08: ok, 8 attempts, 8 candidates, no errors, completed 2026-12-09 00:14:45 CET. AMD and INTC daily supplements ready, 251 observations through Dec 7, EMA200 ready. Six other candidates close momentum only. Restart restored attempts but discarded candidates (unavailable); expected current limitation.
- Signals shows 95/96 buckets, one shared gap, contiguous 59/96, remaining 37 for all seven crypto. Root cause unverified. Stock intraday warmup 28/96. Do not interpolate or relax continuity.
- Championship preseason table/ties and compact Signals visually verified. Technical Analysis detail layout, chart intervals and strategy click details still require testing. Official season disabled.
- Branding corners improved; no source PNG modification.

## Ordered work
A. Persist Stock Discovery completed snapshot and partial scan progress, with schema validation, last successful results, timestamps and explicit stale/current status. Preserve reserve-before-request and fail-closed storage behavior; no retries of reserved symbols after restart; no extra provider requests. Test migration from old reservations, restart mid-scan and completed scan, storage errors, watched exclusions, freshness, and scan rollover. 
B. Diagnose shared collection gaps using observed/received timestamps, polling failures, duplicate observations and restart evidence; no invented data. 
C. Incremental persistent championship state, immutable evidence and receipts, deterministic equivalence with replay, crash-safe idempotency, exact period valuations, no lookahead; separate preseason/official. 
D. Official season readiness: freeze versioned strategies, start capital, fees, spread, universe and calendar; verify Jan 1 2027 local boundary, restart and missing-data behavior. Do not enable until explicitly validated. C/D take precedence over new markets if schedule tight.
E. General market registry (market/exchange identity, currency, timezone, session/calendar, reference index, source capability and opt-in). Unknown status distinct from closed. 
F. Start USA, Sweden (XSTO/OMXS30), Germany (Xetra/DAX), Japan (Tokyo/Nikkei 225). Easy Stock/Yahoo local snapshots first for new markets, exact symbol and currency validation; no hardcoded USD/NASDAQ assumptions. Candidate examples INVE-B.ST, VOLV-B.ST, SAAB-B.ST, ATCO-A.ST, SAP.DE, SIE.DE, 7203.T, 6758.T; verify all sources and calendars. Native currency with optional synchronized SEK conversion. Daily analysis independent from intraday; no fabricated intraday/volume data. UK, Hong Kong, France, Switzerland, India, Taiwan, South Korea possible later. Broad discovery needs bounded provider access; existing Easy Stock only configured instruments.
G. Dynamic Market Focus: default Auto Focus, active markets expanded first; closed collapsed, manual/all modes and pin favorites, preserve selected detail and manual expansion. Calendar/timezone/DST/lunch/holiday awareness; provider-only status labelled. No guessed countdowns.
H. Dynamic Stock Focus: attention score distinct from direction/trading signal. Highlight unusual positive AND negative moves, momentum, volume anomaly (if available), breakout, relative strength and volatility. Proposed weights 25/20/20/15/10/10 are experimental; version and validate, distinguish missing data and stale sources, avoid fake precision, stable ranking/hysteresis. Start available data only. Discovery remains separate. Later extend to crypto/commodities/indices.
I. Strategy development/equity curves from persisted valuations, no fictional curves.
J. CI Node24 migration, verify action versions.
K. Docs/version bump, green CI, beta release, HA acceptance. No stable promotion until verified.

Keep current polling budgets, quote ledgers and official competition rules intact unless deliberately versioned and tested. No unrequested production changes. 

## Stage D acceptance gates
- Candidate rule manifest and source hashes; five core crypto instruments, eight strategies; watchlist excluded.
- Official runtime remains locked. Read-only readiness diagnostics and isolated non-official calendar rehearsal.
- HA verification required: A restart cache, B diagnostic endpoint, C catch-up/delta/full audit and timing/storage, D manifest/readiness and exact year boundary. No activation before explicit approval. Stable 2027.1.0 and Championship remain higher priority than E–J.

## E implementation
Versioned market registry, explicit market/expected listing identity and capability matrix; existing opt-in collector inventory exposed via authenticated read-only endpoint and additive sensor metadata. International equity candidates disabled until F validation. No authoritative calendar yet; provider-only status and unknown distinguished. Existing quote IDs and frozen Championship sources untouched.

## F implementation
Opt-in local Easy Stock international stocks, native currencies and exchange-local daily analysis, cache-only chart history. No extra MarketInsights provider calls or Championship changes. HA source validation pending; calendar and FX conversion deferred.

## G implementation
Browser-local Auto/Manual/All market focus, grouped by explicit market identity, stable ordering by fresh provider evidence, pinned and manually expanded sections retained, selected detail preserved. Unknown remains visible and distinct from closed. No authoritative calendar, lunch/holiday inference or countdowns; these remain future calendar work. No extra collection calls.

## H implementation
Experimental versioned attention model with daily and US sampled profiles; absolute movement, momentum, close breakout and volatility. Volume and relative strength unavailable explicitly (70% weight coverage). Separate profile ordering with hysteresis and browser-local opt-out; no additional provider calls, signals or Championship changes. HA calibration/verification pending.

## I implementation (backend)
Read-only bounded equity history from committed projections, sealed terminal included, missing marks null, exact decimal values and shared calendar axis. Existing report statistics extended without changing frozen strategy sources. Full-year chart paging remains future work; official remains locked.

I frontend: all eight committed strategy equity curves, current standings period, legend toggles and missing valuation gaps. No changes to frozen strategy sources.

## J implementation
CI and beta verification use SHA-pinned Node24-native checkout v7.0.1, setup-python v7.1.0, setup-node v7.2.0. Python 3.13 unchanged; Node.js 24 selected explicitly for syntax and frontend regression tests, with version checks and automatic package-manager cache disabled. Checkout credentials are not persisted. Existing CI test commands, branch triggers, release permissions, concurrency, immutable tag guard and publish logic unchanged. Dev CI verifies the common toolchain; actual beta workflow/publish is verified only during the approved K release. No runtime or frozen strategy sources changed.

## K release candidate
Manifest and card synchronized to 2026.12.0b18. See [b18 acceptance checklist](b18-acceptance.md). A–J implemented and standalone CI verified before release preparation. HA acceptance remains pending; main and official activation are separate gates.
