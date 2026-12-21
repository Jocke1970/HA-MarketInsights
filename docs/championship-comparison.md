# b28: Read-only Championship comparison

The Championship comparison panel consumes the existing validated committed
equity-curve response for the selected period. It does not change or
re-rank standings, calculate signals, add new assets, execute trades or
write storage. All eight existing crypto simulation strategies are shown,
regardless of which lines are visible in the chart. The provisional cutoff
is excluded; a sealed terminal valuation may be included.

- Period return is the simple percentage change between the same first and
  last committed valuation times, requiring two marks, valid endpoints and
  strictly positive initial equity. Difference vs Buy & Hold and Cash Only
  is in percentage points, not a ratio. Missing benchmark endpoints make
  that comparison unavailable.
- Drawdown is the maximum peak-to-trough drop on observed marks; where marks
  are missing it is explicitly a lower bound. No assumed/interpolated marks.
- Daily risk uses simple returns between exact 24-hour endpoints, 96
  quarter-hour steps apart, anchored to the period start in UTC. All eight
  strategies must have usable endpoints for a pair to be included. Interior
  intraday marks are not needed for a daily endpoint return. The number of
  common pairs and possible pairs is reported; no gap-spanning returns.
- Annualized daily volatility is sample standard deviation times sqrt(365).
  Annualized Sharpe is mean daily return divided by sample standard
  deviation times sqrt(365), using an explicit zero risk-free assumption.
  At least 14 common 24h returns and 90% pair coverage are required for
  experimental risk metrics; zero volatility leaves Sharpe undefined.
  Delta Sharpe compares the same dates with Buy & Hold. This short minimum
  is a monitoring choice, not statistically robust evidence of future
  performance. Day/week windows typically have no risk metrics.
- The panel is descriptive, not an expected annual return, and can differ
  from standings because standings may include the current provisional mark.

The existing 31-day bound on the curve endpoint remains. The adaptive vs
strict model historical replay and equity/crypto cross-market comparison are
not part of this panel; different sampling frequencies are not mixed.
