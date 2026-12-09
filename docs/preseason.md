# Preseason runtime prototype b6

After each successful crypto collection, a read-only executor job calculates analysis and replays recorded SQLite quotes from the proposed December 6 local start. The Preseason sensor exposes analysis, simulated signals, strategy metrics and period tables. Two score sensors per crypto instrument expose numeric values or unknown during warmup. The bundled premium card shows the selected instrument analysis and recorded replay standings. No version suffix needed in the resource URL.

Official season execution is disabled. Results are reconstructed after restart, not stored as permanent live transactions. Changing configured coins changes the replay universe; do not treat results as an official competition. Whole-preseason replay each poll may become expensive, and the integration needs practical performance and HA lifecycle testing. Fixed 15-minute contiguous observed buckets may be interrupted by delayed/duplicate provider samples; use 15-minute polling and monitor coverage. No automatic archive or persistent live execution in this beta.

## b18 C2 — persistent preseason runtime

The runtime now uses the incremental engine in its executor after successful crypto collection. Preseason IDs include the full rules fingerprint of the provisional universe; changing competition coins starts a separate run, not a rewrite. Watchlist-only coins do not alter the run. Up to 96 new decision ticks are processed per successful poll (one UTC day); `catching_up` and target/as-of make lag explicit. Analysis continues if championship storage fails; no silent substitution of a new replay leaderboard. Official remains disabled.

Completed day/week/month/season tables are archived in the same transaction as the checkpoint and interval journals, once their closing boundary is committed. Incomparable tables are stored without ranks; no fabricated marks. At the final season cutoff an immutable terminal event is sealed with its receipt digest and no executions at the boundary. The last archive per kind and total archive count are exposed in sensor attributes. Intermediate current-period marks remain provisional.

A single read transaction obtains consistent quote input across the universe. Full receipt-prefix validation and historical report reconstruction still run each poll (not yet a truly bounded ledger cursor). Catch-up limits strategy evaluations, not historical I/O. Performance needs measurement on the target Raspberry Pi; calculation_ms is exposed. No official activation or rule changes.

C3a runtime history_mode=compact_projection_full_input_audit. Compact results avoid repeated decoding of full historical signal evidence; full journal audit on restart or explicit call. Complete quote-prefix integrity check retained. Runtime timing on Raspberry Pi remains pending.

C3b: history_mode=incremental_summary_full_input_audit. Running statistics replace full historical result reconstruction in HA; exact boundary marks and archive results are retained. The complete quote input audit remains in place. Raspberry Pi performance has not yet been measured.

C3c: history_mode=incremental_summary_receipt_cursor. Receipt cursor reads new source rows under the same SQLite snapshot, with full audit on restart or possible historical mutation. receipt_mode, receipt_rows_read, quote_count and calculation_ms allow HA performance acceptance. No extra provider calls; no official activation. The source insert journal grows with successful quote insertions; monitor storage.
