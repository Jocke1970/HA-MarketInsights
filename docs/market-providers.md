# Market providers

CoinGecko remains the active crypto source. The instrument catalogue contains candidate equities, indices and FX pairs; it does not assert provider coverage.

Twelve Data Basic is a candidate for US equities and FX; Swedish exchange access, index entitlements, local display rights and timestamp semantics must be checked before activation. Yahoo Finance/yfinance is unofficial and subject to provider terms; not selected as the default. Do not silently substitute estimated or stale prices.

Provider adapters must preserve native currency, observation time, receipt time and source. Index values are points, not tradable currency amounts. Separate collectors should isolate failures and schedules. Market calendar support must include holidays, time zones and early closes before trading simulation. FX conversion must use timestamped observations available at decision time.

References: https://twelvedata.com/pricing ; https://twelvedata.com/terms ; https://github.com/ranaroussi/yfinance
