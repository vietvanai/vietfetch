# VietFetch 0.8.0 release engineering QA

## Verified preview packages

GitHub Actions built and tested these packages from commit `431aa02`. The downloaded archives matched the Actions SHA-256 digests. Every enclosed file listed in `SHA256SUMS.txt` matched its recorded hash.

| Target | Package | Native verification |
|---|---|---|
| Windows Server 2022 x64 | EXE and MSI installers, Portable ZIP | Installed, launched and uninstalled both installers in temporary folders. Extracted and launched the portable version. |
| macOS 15 Intel | x86_64 DMG | Verified and mounted the DMG, copied the app and console host, and ran both. |
| macOS 15 Apple Silicon | arm64 DMG | Verified and mounted the DMG, copied the app and console host, and ran both. |

[Build logs, reports and downloads](https://github.com/vietvanai/vietfetch/actions/runs/46781838989)

The macOS installer icon is generated from the approved logo A PNG master. A local ICNS conversion retained the exact 1024 × 1024 RGBA pixels. The desktop lockups and browser extension icons remain the approved artwork.

## Review and release gates

| Area | Checked | Remaining beta acceptance |
|---|---|---|
| Download logic and data | CI exercises local HTTP ranges, retries, schedules, pause/resume, publication recovery, archive verification and legacy database changes. Cross-platform batch reservation resolves directory aliases. | Confirm upgrade with real client OS configurations. An upgrade from the original v0.8 checkpoint retained its download ID and resumed at a nonzero byte range. Run multi-GiB downloads, removable media, disk-full and production HTTPS/CDN fixtures. |
| Browser and security | Bundle smoke validates the console host's framed response and registration preview. The source integration requires explicit desktop consent, exact extension IDs and isolated application data in smoke tests. A frozen Linux host registered and unregistered in a disposable Chromium configuration. | Run extension-to-download tests in actual target browser profiles. Review Windows named-pipe timeouts and ACLs. |
| Credential Vault | Local tests confirm no secret token in SQLite, explicit resume after restart and removal of entries. Windows and both macOS runners exercised the real vault. | Validate user-facing consent and access behavior on client machines. |
| Performance | A Linux fixture read 1,000, 5,000 and 10,000 SQLite download records in median 5.5, 30.6 and 58.6 ms, respectively. The values exclude GUI rendering. The table now skips writes for unchanged rows and stops repainting while hidden. | Measure GUI responsiveness and memory with a large active library on client systems. |
| UX and UI | Both macOS architectures and Windows passed the compact layout and desktop suite on the verified preview. | Validate tray behavior, keyboard navigation, display scaling and accessibility on supported systems. |
| Updates and release | Optional background update discovery reads the public VietFetch release feed. The application validates package version tags before offering the release page. | Provision signing and notarization, verify authenticated update payloads and validate installation, upgrade and rollback before public beta. |

[Windows Credential Manager regression log](https://github.com/vietvanai/vietfetch/actions/runs/46782948669/job/143125546682)

## Historical source QA

These findings describe the original source archive before the verified packages listed above.

## Local evidence

- Original v0.8 source archive SHA-256: verified against supplied checksum before copying.
- 105 non-GUI tests PASS, including 7 new packaging gate tests. Logs: `qa/release_preview_regression.txt`.
- 10 desktop tests PASS using Tkinter/Xvfb. Logs: `qa/release_preview_ui.txt`.
- Total: 115 tests PASS, no failures. Individual suites were run in separate processes on Linux.
- Isolated source smoke PASS, including library, brand assets, theme and locale. See `qa/release_preview_source_smoke.json`.
- Workflow YAML parsed; upload step follows required package QA step. Python source compilation succeeded.
- Guard for install/uninstall QA rejects execution outside disposable GitHub-hosted runners.
- Basic scan did not find common private-key/token file patterns. This is not an exhaustive security audit.

## Native gates pending

The platform-specific build, installer compiler, package mount, executable smoke, actual install/uninstall, signing, browser handoff and acceptance tests require Windows/macOS runners. A Windows Server 2022 CI job does not certify Windows 10/11 end-user compatibility. macOS 15 runner results would not certify macOS 13/14. Windows ARM64 and MSI are not configured. The smoke evidence ties the two main executable hashes to the fresh build ID; it is not a signature or exhaustive verification of every dependency. GitHub Actions uses manual workflow dispatch to control compute use. All real artifacts must be considered unsigned previews unless properly signed/notarized later.

The application source remains version 0.8.0. This increment changes release engineering, not the download engine. System tray, Credential Vault, auto-update, and Rust/Tauri remain pending native validation and implementation.
