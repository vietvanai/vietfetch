# VietFetch v0.4 — QA report

Status: pre-alpha, brand integration and compatibility only. Linux / Python 3.13 / Tk / Xvfb with localhost HTTP fixture. No actual Windows/macOS build or signing performed.

| Suite | Passed | Scope |
|---|---:|---|
| Engine | 23/23 | real transfer, integrity, recovery, collision, limits |
| Batch | 4/4 | expansion and validation |
| Scheduler | 11/11 | scheduling, stop, cancel, migration |
| Brand | 7/7 | version alias, old data paths and checkpoint names, PNG/ICO/ICNS structure, SVG outlines |
| Desktop UI | 5/5 | real fixture download, batch, schedule, resize, branding/theme |
| Total | 50/50 | independent suite runs |

Separate cross-version check: actual FlowDown 0.3 source produced a paused file/checkpoint; VietFetch 0.4 reopened the same SQLite library, retained ID, resumed a nonzero byte range, and verified SHA-256 and byte equality. See `qa/upgrade_v03_v04.txt`; reproducible via `python tools/verify_upgrade.py /path/to/FlowDown_v0.3`.

Initial all-in-one run passed the historical 42 tests but failed a new test due to incorrect private method name. Corrected test to `_workdir`. Also explicitly closed a SQLite test fixture connection. The next combined run timed out during the scheduler stop test, with cause not confirmed. The isolated scheduler suite (11/11) and all other isolated suites subsequently passed. Do not interpret this as a clean combined-run pass; repeat stress tests on native OS before release. No scheduler/transfer logic changed beyond the product User-Agent and error names.

Visual review: identity board inspected after geometry refinements; light/dark screenshot of running application inspected. Sidebar logo is visible and within its panel. `branding/qa/svg-audit.txt` reports symbol 100/100, horizontal 92/100, stacked 90/100 and app icon 99/100; these are heuristic structure checks, not trademark clearance. Letter-angle warnings retained intentionally for Inter outlines. A Chromium screenshot of the auxiliary HTML visual sheet timed out; the image board and rendered PNGs were inspected instead.

Data safety: intentionally retain the `flowdown` implementation namespace, default FlowDown data directory, manager lock and `.flowdown-ID` directories. No migration copies or deletes user files. Close the old app before starting new one. Explicit URL reconfirmation is still required after restart.

Pending: native icon acceptance, unsigned native build CI, signing/notarization, production installer, Rust/Tauri port, global bandwidth limit, adaptive retry, browser integration, native DPI/accessibility and stress tests. No trademark clearance.
