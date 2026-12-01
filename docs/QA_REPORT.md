# VietFetch v0.8.0 — QA report

Pre-alpha release-hardening reference build. Linux x86_64, Python 3.13.5, Tkinter/Xvfb. Temporary libraries and local HTTP fixtures only. Suites ran separately; no native Windows/macOS binary was built or run.

| Suite | Tests | Evidence |
|---|---:|---|
| Engine | 23/23 | qa/engine_v08.txt |
| Smart download | 19/19 | qa/smart_v08.txt |
| Scheduler | 11/11 | qa/schedule_v08.txt |
| Batch | 4/4 | qa/batch_v08.txt |
| Brand | 7/7 | qa/brand_v08.txt |
| Browser protocol | 17/17 | qa/browser_v08.txt |
| Groups | 7/7 | qa/groups_v08.txt |
| Desktop UI | 10/10 | qa/ui_v08.txt |
| Release reliability | 10/10 | qa/release_v08.txt |
| **Total** | **108/108** | qa/test_results_v08.txt |

Additional independent checks, not included in 108: source CLI smoke using Tkinter/Xvfb (`qa/source_smoke_v08.json`); actual v0.7 source produced a partial HTTP download, v0.8 opened the same library and resumed at a nonzero byte range with identical ID and SHA-256 (`qa/upgrade_v07_v08.txt`).

## Reliability changes and evidence

- Persist verified size and SHA-256 before no-clobber hard link. Real subprocess forcibly exits immediately before or after link. Startup completes only a same-inode regular target/stage with the matching recorded size/hash; no network request on recovered completion. A replaced inode (even identical bytes) or modified shared inode stays unresolved, retaining partials. No new target is created by recovery. A crash before link requires renewed URL and safely resumes. Journal columns are nullable additive SQLite migration. No change to legacy IDs, paths or checkpoint format.
- Simulated low free space before ranged transfer and unknown-size merge; no target written; single-mode partial bytes retained. Injected ENOSPC during checkpoint and publish; no automatic retry of disk errors; old validated prefix retained and resumed with exact final SHA-256. Tests inject failures; do not claim actual physical disk exhaustion. Stage creation unlinks its own entry before exclusive creation, protecting another file that shared a hard link to an old stage.
- 128 MiB real HTTP file transferred through four configured range workers, independently recomputed expected SHA-256 matched actual file. Not a bandwidth benchmark, 4 GiB+ stress test or production CDN test.
- Packaged executable smoke command added: temporary Tkinter/SQLite library, icons, theme/locale, paused record. Native workflow now invokes release tests and executable/host smoke before artifact upload; bundled extension source and manual registration instructions. Workflow unexecuted: PyInstaller, Cargo, keyring, pystray unavailable; only source-mode smoke executed on Linux.

## Remaining release blockers

- Native Windows/macOS packaging, signing, installers, browser E2E, actual Windows pipe/ACL, filesystem matrix, hardware disk full, database storage exhaustion, TLS/CDN and multi-GiB stress testing. Native smoke scripts configured but not executed on either OS. No new EXE/MSI/DMG. Do not claim target runner architecture or platform compatibility from these results.
- Publication recovery hashes the existing file during startup and may delay launching on large files. It is not a guarantee against physical power loss, concurrent external modifications, malicious local users or unsupported filesystems. The v0.8 journal cannot automatically reconcile a stuck publication made by v0.7 before journal support. Conservative disk estimate may reject work with an old stage still present until space is freed; no automatic destructive cleanup of uncertain data.
- Browser extension remains manual and unverified in native browsers; no cookie/credential collection. Full Chromium browser E2E remained blocked in v0.6. No tray/vault, recurrence, site grabber, Rust/Tauri or public release. See RELEASE_CHECKLIST.md for explicit native gates.

## Release-engineering follow-up

See `RELEASE_ENGINEERING_QA.md` for the 115/115 Linux result, the fresh Git/CI handover, and the additional unexecuted native installer gates. Prior v0.8 QA remains historical evidence; this is still not a native release.
