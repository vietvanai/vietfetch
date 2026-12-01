# VietFetch — Quality gates v0.5

| Gate | Current evidence | Remaining |
|---|---|---|
| Brand and compatibility | 7/7 brand regression tests | Native icons, trademark clearance |
| Reference HTTP engine | 23/23 regression tests | Large files, TLS/CDN, disk-full, filesystem matrix |
| Desktop UI | 7/7 UI tests, Linux Xvfb screenshot review | Windows/macOS DPI, accessibility, real user QA |
| Smart download | 4/4 batch, 11/11 scheduler, 19/19 smart engine tests | Hard network cap, group actions, recurrence, durable host cooldown |
| Secure link storage | Pending | Platform vault consent/expiry/deletion, secret-free logs |
| Browser integration | Pending | Least-privilege extension, native messaging, host registration, consent, fixtures |
| Rust/Tauri | Blocked in current runtime (Cargo unavailable) | Port and parity against HTTP/recovery/queue fixtures |
| Release | Pending | Native build, signing/notarization, installer and upgrade/uninstall QA |

Next: use a non-network native-messaging transport; explicit selected-link consent, no public listener or silent cookie harvesting. Integrate platform credential storage only with user opt-in. Validate message schema, origin and file paths. Build/verify both OS targets on native runners before claiming installers work. Maintain the reference backend until parity is demonstrated.
