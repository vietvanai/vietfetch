# VietFetch v0.6.0 — QA report

Reference pre-alpha, Linux x86_64, Python 3.13.5, Tkinter/Xvfb. Actual automated test execution in isolated temporary libraries and local HTTP fixtures. No production data, browser profile or user registry modified. No native Windows/macOS installers built or signed.

| Suite | Result | Evidence |
|---|---:|---|
| Engine | 23/23 | qa/engine_v06.txt |
| Smart download | 19/19 | qa/smart_v06.txt |
| Scheduler | 11/11 | qa/schedule_v06.txt |
| Batch | 4/4 | qa/batch_v06.txt |
| Brand/storage | 7/7 | qa/brand_v06.txt |
| Desktop UI | 8/8 | qa/ui_v06.txt |
| Native messaging protocol/IPC/registration | 15/15 | qa/browser_v06.txt |
| Total | 87/87 | Separate suite executions |

## Browser gate

PASS: strict framed JSON byte lengths/limits, malformed JSON/depth/duplicate keys, URL scheme and userinfo checks, disallow arbitrary file paths/headers/cookies/action, session token comparison and rotation, bounded pending queue, disabled session, POSIX mode 0600, actual subprocess host reading/writing binary frames, manifest allowlist and dry-run/apply/remove in a disposable home, existing configuration conflict refusal. Desktop UI integration verifies no HTTP request or DB job before consent, cancel without a job, explicit destination and SHA-256 matched download via local HTTP fixture, disable clears session. All 15 browser suite checks and 8 UI tests passed on Linux. Chrome/Firefox extension scripts syntax-checked with Node. These checks do not prove production browser compatibility or comprehensive security.

BLOCKED: real Chromium 144 E2E via Playwright timed out during launch_persistent_context (15 s; missing D-Bus connections in logs; root cause not proven). No full-browser E2E checks counted as pass. Log: qa/chromium_e2e_v06.txt. Test harness included in tools/chromium_e2e.py; after initial launch failure added disposable custom profile manifest copy (not verified by completed E2E). Firefox, Edge, Brave, Safari, Windows named pipes/Registry and macOS runtime not exercised on real target platforms. No browser store release or signing.

## Visual QA

Captured actual Tk desktop on Xvfb and inspected desktop and browser review/settings images. Source URL shown for explicit review; destination remains blank and must be supplied. Dark mode capture included. Screenshots use local/illustrative fixtures, not real downloads or native Windows/macOS UI. Extension popup source has dark/light CSS but was not rendered in a completed Chromium E2E run.

## Compatibility and remaining work

No engine DB schema change between 0.5 and 0.6. Legacy FlowDown directory/module compatibility retained; engine, scheduler and v0.4 schema migration tests pass. No new live cross-version Windows/macOS migration run. Native host defaults to the OS default library; custom --data-dir is not reachable by default host. Handoff intentionally opt-in per process, no auto-open on browser message, no automatic interception of browser downloads, no cookie/header collection, no OS credential vault. Same-user trust boundary; POSIX permissions tested, Windows inherited ACL not audited. A malicious local peer can hold a partial IPC frame open, so stronger bounded read timeouts, session lifecycle and multi-user ACL testing are required before production. Group scheduling, tray, vault, actual Rust/Tauri port, large-file/disk-full/target OS QA remain pending. Existing limits on HTTP range, validator, hard link, host cooldown and payload rate remain as described in earlier QA reports.
