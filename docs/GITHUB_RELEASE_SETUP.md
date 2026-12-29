# VietFetch 0.9.0 RC2 · Native preview builds

## GitHub Actions

[Source checks](../.github/workflows/source-checks.yml) run on pull requests to main, main pushes and release branches. They exercise Python 3.10 and 3.12, the Node browser tests, Tk on Xvfb and isolated startup. The [project page](../site/README.md) has a separate browser test.

The [native preview workflow](../.github/workflows/native-preview.yml) runs on relevant pushes to `main`, `feat/remember-appearance` and `release/**` and supports manual dispatch. The workflow builds unsigned previews and uploads artifacts after runtime, desktop, executable and package checks. Consult the Actions run for results for a specific commit. Preview CI does not publish a GitHub Release.

## Native targets

| Target | Runner | Output |
|---|---|---|
| Windows x64 | windows-2022 | unsigned EXE and MSI installers and portable ZIP |
| macOS Apple Silicon | macos-15, macos-26 | unsigned/ad-hoc DMG arm64 |
| macOS Intel | macos-15-intel, macos-26-intel | unsigned/ad-hoc DMG x86_64 |

Windows ARM64, macOS 13/14, Windows client OS acceptance and notarized releases are not included. Runner architectures are validated at runtime. Current reference: https://docs.github.com/en/actions/reference/runners/github-hosted-runners . Windows runner image lists Inno Setup 6: https://github.com/actions/runner-images/blob/main/images/windows/Windows2022-Readme.md . If tool versions or runner labels change, fail rather than silently bypassing checks.

## Build / package gates

1. Fresh checkout, runtime architecture + Tk check.
2. Each non-GUI unittest suite runs in a separate process with 180 s timeout; desktop tests run independently.
3. Install pinned PyInstaller 6.12.0 and build app + independent stdio host into a fresh dist directory. No data migration during build.
4. Smoke bundled Tkinter/UI/theme/locale/assets/SQLite in a temporary library; invalid native frame must be rejected. Build UUID, executable SHA-256 and architecture bind smoke evidence to packaging.
5. Package with Inno Setup 6 (per-user; no elevation, auto-launch, browser registration or data deletion) plus per-machine WiX MSI and portable ZIP, or `hdiutil create` / `hdiutil verify` on macOS. DMG contains an entire folder with app, host and registration documentation.
6. Disposable hosted runner verifies portable ZIP or installs/uninstalls the Windows preview in a temporary location; macOS copies out from a mounted DMG and smoke-tests the copied app and host. Automated install/uninstall is not allowed on local/self-hosted runners. The individual Actions run records the outcome. Native install tests do not prove every hardware/OS/real-browser edge case.
7. Generate SHA256SUMS.txt covering outputs/reports and upload only if all required steps succeeded. No signing credentials or publication secrets in the source.

## Manual native build

Use Python 3.12 and Tk, an empty `dist/` and `release-out/` path (move any previous output away; do not delete data folders), and Inno Setup 6 plus WiX CLI 5.0.2 on Windows. On macOS use system `hdiutil`. Install the desktop dependencies on both platforms.

```bash
python -m pip install -r requirements-desktop.txt
python tools/check_target.py
python tools/run_release_tests.py
python -m unittest discover -s tests -p test_ui.py -v
python -m pip install pyinstaller==6.12.0
python tools/build_preview.py
python tools/smoke_preview.py
python tools/package_native.py
```

`tools/verify_package.py` is restricted to GitHub-hosted runners. For personal test devices, follow RELEASE_CHECKLIST.md and PREVIEW_NOTICE.txt, and use an isolated profile. Do not disable operating-system security or use unsigned previews as public releases. The native host and browser extensions are included; registration remains manual. Before uninstall/move, unregister any previously installed browser host using the documented exact registration parameters. Existing data remain in the legacy FlowDown library. Native package smoke exercises hiding to the tray and restoring the window. Credential Vault uses the native OS backend. Update checks open a release page after confirmation. The application does not install updates automatically.


## Cutting a release

1. Record the exact commit, channel and [acceptance evidence](RELEASE_CHECKLIST.md). Match the desktop version, browser manifests and preview notice. For RC2 use `v0.9.0-rc.2` and mark it **pre-release**. The desktop update checker ignores RC tags.
2. Keep a source preview distinct from an installer release. Document limitations and migration steps. GitHub supplies source ZIP and tar archives with a tag. Do not attach internal builds or credentials.
3. For a stable installer, complete native testing, licensing and signing first. Confirm the Windows signature and macOS notarization for the exact uploaded bytes. Recompute SHA256SUMS.txt after signing and compare with the downloaded files.
4. Confirm the tag points at the reviewed commit and open the release links in a fresh browser. If the files need changes, issue a new version and explain why.
