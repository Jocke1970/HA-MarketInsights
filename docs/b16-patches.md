# b16 patch 1
Actual AMD Twelve Data sample confirms XNGS for search and quote. Accept NASDAQ operating/segment MICs, persist exact MIC, validate exact quote identity, preserve internal equity:XNAS IDs. Exclude observed stablecoin and gold-backed tokens from general Discovery; no extra provider calls. Session gap segmentation and strict 24h sparkline range; index color matches previous close. Signal groups and championship period labels, empty search and discovery CSS. Crypto continuity policy unchanged pending separate diagnostics. No version bump or beta promotion.

## Patch 2: crypto quality diagnostics
Read-only 96 completed bucket window, count actual observations, contiguous tail, missing prefix, internal/trailing gaps, latest gap and completed quote age. No interpolation or history writes. Existing evaluation, scores, strategy versions and replay inputs unchanged. A missing prefix means no earlier observations in the queried history, not proof of initial installation. Diagnostics do not identify the root cause of a gap (provider delay, poll jitter, restart, etc.).

## Patch 3: Discovery Score v2
Directional weights 25/15 for 24h/7d; turnover bonus up to 10 only with positive confirmation on both horizons. Flat assets score 50, mixed/falling assets get no volume bonus. Versioned API method and UI explanation, deterministic regression cases. No changes to signal, portfolio or championship models, no additional provider calls. No claim of predictive validation.
