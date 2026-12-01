# VietFetch v0.5.0 — QA report

Status: reference pre-alpha. Linux x86_64, Python 3.13.5, Tkinter/Xvfb, isolated real HTTP fixtures. No Windows or macOS binaries built or tested; no code signing. Cargo unavailable.

| Suite | Pass | Evidence |
|---|---:|---|
| Engine | 23/23 | qa/engine_v05.txt |
| Batch | 4/4 | qa/batch_v05.txt |
| Schedule | 11/11 | qa/schedule_v05.txt |
| Brand and storage | 7/7 | qa/brand_v05.txt |
| Smart download | 19/19 | qa/smart_v05.txt |
| UI (after layout fix) | 7/7 | qa/ui_v05_final.txt |
| Total | 71/71 | Separate suite executions, not a single-run result |

## Tested behavior
- Real bytes and expected SHA-256; partial segment interruption and nonzero-offset recovery; retry count, 429 delay, HTTP-date parser, retry budget, no retry on 403, long delay handling, no automatic retry outside schedule, pause/restart/disable while retry waits, shared hostname cooldown in same process.
- Two simultaneous transfers through separate fixture hostnames share one 2 MiB/s limiter; elapsed time consistent with aggregate byte cap; dynamic disable and cooperative cancellation.
- Priority dispatch without preemption; persisted queue metadata and settings; additive migration using a schema with v0.5 columns/table removed; older data path retained. This is a schema-compatibility test, not a live migration from every older OS/build.
- UI actual HTTP transfer, batch, schedule, light/dark, EN/VI, settings save, group filter through locale switch; 1000x650 geometry check including action button bounds. Initial screenshot showed clipped lower action rows at 1240x760; reserved bottom space, reduced initial table height, centered dialogs and themed combobox. Reran 7 UI tests; all passed. Reviewed four updated screenshots.

## Boundaries
Aggregate limiter paces payload before writing, not OS wire-level traffic; initial bounded credit and socket buffers allow bursts. Retry is capped and origin hostname cooldown is process-local; redirects/host aliases can share a server but are not deduplicated by IP. Retry-After over 300 s stops automatic attempts rather than retrying early; a long cooldown can leave manual resume queued during current session. No automatic transfer after restart without explicit URL. No background service, group schedule, group actions, vault, extension, Rust/Tauri migration or signed installer yet. Existing hard-link publication limits and single-stream restart behavior remain. Retry-safe content depends on trusted strong ETag and expected SHA-256 when applicable. Old v0.4 all-suite timeout was not reproduced or resolved in a single combined run here; evidence is per-suite execution.
