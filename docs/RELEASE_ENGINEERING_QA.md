# Release engineering QA - VietFetch 0.8.0

Status: source-level pre-alpha; native CI not run. No EXE, DMG, MSI, signing, or release publication was produced.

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
