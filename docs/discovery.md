# Crypto Discovery

Top 100 market-cap universe via CoinGecko markets, hourly cache; trending every six hours, separate from ranking. USD, minimum market cap 100M and daily reported volume 5M. Stablecoin/wrapped/gold-backed exclusions are heuristic, not exhaustive.

## Score v2 (b16)

Let D = clamp(24h percentage change / 10, -1, 1), W = clamp(7d percentage change / 25, -1, 1), T = clamp(reported daily volume / market cap / 0.15, 0, 1).

Score = round(50 + 25*D + 15*W + 10*T*max(0,min(D,W)), 1).

Range 10–100. Flat on both horizons = 50 regardless of volume. Volume provides a bounded bonus only when both horizons are positive, proportional to the weaker normalized momentum. The two horizons overlap; this is a heuristic screening rank, not independent evidence, probability, liquidity guarantee or a risk-adjusted prediction. High scores can reflect already extended moves. No volatility or order-book data is used. Trending remains informational. Existing v1 scores are not comparable to v2 scores. No historical scores rewritten.

## Collection and isolation

Already watched coins excluded. Manual admin-only watchlist add via existing validation. No quote ledger or championship writes. In-memory cache, reloaded on integration restart; default enabled, options toggle. One market request per hour and one trending request per six hours in steady state; cadence follows successful primary polls. No additional provider requests for v2.
