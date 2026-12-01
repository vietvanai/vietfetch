# VietFetch — Quality gates v0.7

| Gate | Current evidence | Remaining |
|---|---|---|
| Brand and compatibility | 7/7 | Native icons, trademark clearance |
| HTTP reference engine | 23/23 | Large files, TLS/CDN, disk-full, filesystem matrix |
| Desktop UI | 10/10; compact layout regression and actual Xvfb screenshots | Windows/macOS DPI, accessibility, actual user QA |
| Smart download | 4/4 batch, 11/11 scheduler, 19/19 smart | Network cap, recurrence, durable cooldown |
| Smart library | 7/7 group/category | Recurring/group schedule, durable group hold, large libraries |
| Browser protocol | 17/17; POSIX partial frame deadline and previous subprocess/UI consent | Real browser E2E, Windows/macOS registration, pipe/ACL/connect/write timeout |
| Credential storage and tray | Pending | Platform vault opt-in/deletion, notifications, tray and shutdown lifecycle on target OS |
| Rust/Tauri | Blocked: Cargo absent | Port and parity against HTTP/recovery/queue fixtures |
| Release | Pending | Native build/test/signing, installer/uninstall, host packaging QA |

Next priority is target OS validation before further expanding scope: run preview workflow on both OSes, verify native browser handoff with disposable profiles, verify packaged UI and icons, run filesystem/disk-full/large-file tests. Integrate tray and opt-in credential vault only with actual platform testing. Preserve 98 regression checks; no production readiness without native E2E evidence.
