# VietFetch v0.7.0 — QA report

Pre-alpha reference build. Linux x86_64, Python 3.13.5, Tkinter/Xvfb. All tests executed against isolated temporary libraries/local HTTP fixtures, not real user data. The eight suites ran separately, not a single combined process.

| Suite | Result | Evidence |
|---|---:|---|
| Engine | 23/23 | qa/engine_v07.txt |
| Smart download | 19/19 | qa/smart_v07.txt |
| Scheduler | 11/11 | qa/schedule_v07.txt |
| Batch | 4/4 | qa/batch_v07.txt |
| Brand and storage compatibility | 7/7 | qa/brand_v07.txt |
| Browser protocol, IPC, registration | 17/17 | qa/browser_v07.txt |
| Group management and classification | 7/7 | qa/groups_v07.txt |
| Desktop UI | 10/10 | qa/ui_v07.txt |
| Total | 98/98 | qa/test_results_v07.txt |

## New and regression checks
- Exact group scope; pause and resume actual local HTTP transfers, retain checkpoint progress, verify both file bytes and SHA-256. Unrelated group unchanged; completed files skipped. Dispatch after all eligible group members queued, honoring existing priority. Pause cancels pending one-time schedule, with no request after start time. Resume skips scheduled, error, missing URL and partial single-mode restart; no auto-network after reopening. Category labels are derived solely from extension and are read-only. Group confirmation cancel produces no request; confirmation includes members hidden by category filter and completes both fixture downloads.
- Unix IPC: bound complete frame reads rather than first-byte readiness. Actual local socket sends incomplete header or incomplete body; another host ping succeeds after timeout. Reject negative extended length, zero length, oversize frame and continue serving. This is Linux evidence only. Windows named pipe path unchanged; same-user process can still flood connections; total connect/write timeout and ACL hardening remain pending.
- Visual QA: inspected actual captures at 1240x760 light VI and 1000x650 dark EN. Found right detail pane compressed and language button clipped at 1000x650; changed pack order and navigation density, then captured again. Added compact layout regression covering detail width, language/version and action bounds in both languages. Horizontal scroll remains necessary at compact width; not all columns visible simultaneously. Group dialog includes exact scope, cancellation warning, consent and counts. Screenshots use illustrative records; no actual browser/OS production screenshots.

## Known limitations and release gates
- No DB schema changes in 0.7; legacy library path and checkpoint format retained. Tests cover library reopen and compatibility; not a separate native cross-version migration rehearsal.
- Full browser E2E still blocked as recorded in QA_REPORT_v06.md. Windows/macOS native build, pipe/registry, real browser registration, tray, secure OS vault, notifications and signing not tested/implemented. Rust/Cargo and optional tray/vault dependencies absent. No signed or unsigned target installer created here. No credential collection or auto-restart of secret-bearing links.
- Group commands apply to current snapshot, not a durable hold; new additions unaffected. Group pause cancels one-time schedules; final verification not interrupted. No recurrence or group scheduling. Category is a UI label, not verified file content. IPC change relies on CPython POSIX Connection framing; macOS needs verification.
- Native-preview CI config includes group tests but has not run. Do not describe v0.7 as release-ready. Existing network cap, filesystem, large-file and TLS/CDN limits remain.
