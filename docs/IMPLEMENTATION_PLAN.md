# VietFetch — Quality gates v0.8

| Gate | Current evidence | Remaining |
|---|---|---|
| Existing feature regression | 98/98 re-run | Native parity |
| Release reliability | 10/10 new tests; real process exit before/after publish; 128 MiB; injected storage errors | Real disk-full and DB exhaustion; 4 GiB+, power loss, filesystem matrix |
| Upgrade | Actual v0.7 partial -> v0.8 identical ID and digest | Native backup/restore/uninstall |
| Native build | Source-mode smoke PASS; CI build + binary smoke config | Execute CI on Windows/macOS; actual artifacts and checksum/signing |
| Browser integration | 17/17 protocol and source consent tests | Native real-browser E2E, registry, pipe and ACL |
| UX/UI | 10/10 on Linux Xvfb | native DPI, accessibility, performance |
| Tray / credential storage | Pending | Native implementations and testing |
| Rust/Tauri | Blocked (no Cargo) | Port and full parity |
| Release | Pre-alpha | Complete RELEASE_CHECKLIST.md before public beta |

Next: execute target-native build and smoke workflow (with repository/runner access), validate release gates, then implement opt-in native tray and credential vault with explicit user consent. Preserve source and previous reports. Do not introduce feature breadth at the expense of recovery and native testing.

## Native preview follow-up

Configured explicit Windows x64, macOS Apple Silicon and Intel runners, unsigned EXE/portable ZIP/DMG recipes and post-package QA. Next dependency: create private GitHub repository, push the Git bundle's main branch, run manual native CI and collect evidence. No native build or GitHub push is confirmed yet; tray, vault, signing and updater are blocked on subsequent implementation and native validation.
