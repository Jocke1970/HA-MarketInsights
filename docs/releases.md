# Release process

Develop on dev and verify CI. Bump the integration manifest to a new beta version before promoting the tested commit to beta. A push to beta starts Release beta, runs its own compilation and backend tests, validates the manifest version, and creates a GitHub prerelease with generated notes. It never publishes stable releases, moves existing tags, or overwrites existing releases. A manual workflow dispatch on beta is also supported. Existing releases are skipped, so a new beta version is needed for code changes. The workflow token needs contents: write for the publish job; repository or organization policy may restrict it.

Main and stable releases remain deliberately manual. HA runtime and live provider tests are not covered by the current standalone CI.

## 2026.12.0b10 — UI test beta

- Nearest-point chart crosshair with local timestamp and currency.
- Collapsed watchlist and diagnostics, accessible via toolbar buttons.
- Compact observed trend duration.
- Forex prices displayed with four to five decimals across tiles, chart and watchlist.
- Selected instrument polling interval from its coordinator; crypto collection statistics only shown for crypto.
- No changes to trading rules, polling cadence or historical data retention.
