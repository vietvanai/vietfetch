# VietFetch — Quality gates v0.6

| Gate | Current evidence | Remaining |
|---|---|---|
| Brand and compatibility | 7/7 | Native icons, trademark clearance |
| HTTP reference engine | 23/23 | Large files, TLS/CDN, disk-full, filesystem matrix |
| Desktop UI | 8/8, Linux Xvfb screenshots | Windows/macOS DPI, accessibility, actual user QA |
| Smart download | 4/4 batch, 11/11 scheduler, 19/19 smart | Network cap, group actions, recurrence, durable cooldown |
| Browser handoff protocol | 15/15; actual local native host process and UI confirmation | Real browser E2E, Windows/macOS registration, bounded IPC reads, ACL review |
| Browser extensions | Source for Chromium and Firefox, exact permission checks | Store signing, distribution, target browser testing; Safari separate |
| Credential storage and tray | Pending | Platform vault opt-in/deletion, platform tray lifecycle; no cookie harvesting |
| Rust/Tauri | Blocked: Cargo absent in current runtime | Port and parity against HTTP/recovery/queue fixtures |
| Release | Pending | Native build/test/signing, installer/uninstall, native host packaging QA |

Next release priority: remove platform verification blockers; run the workflow on native Windows/macOS with test profiles, exercise complete browser handoff and validate token/ACL/timeout behavior. Then integrate opt-in OS credential vault and tray with explicit shutdown and restart semantics. Preserve 87 regression checks; do not advertise production readiness without native E2E evidence.
