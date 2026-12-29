# VietFetch 0.9.0 — Native preview acceptance checklist

Revalidate every gate for the exact commit being distributed. Run in a disposable test account or test machine with backed-up data and authorized HTTP fixtures. Preserve logs and checksums. No gate is waived by Linux test counts.

| Gate | Windows 10/11 x64 | macOS 13+ Apple Silicon | macOS Intel | Evidence required |
|---|---|---|---|---|
| Python/Tk version + build architecture | Pending | Pending | Pending | OS version/architecture and build log |
| Clean unsigned preview build | Pending | Pending | Pending | CI artifact and SHA-256 manifest |
| Packaged app + console host smoke | Pending | Pending | Pending | native-smoke-report.json |
| Upgrade from v0.7 with active/paused/completed records | Pending | Pending | Pending | ID/checkpoint, file hashes; backup and restore |
| Parallel 128 MiB and >=4 GiB file fixture | Pending | Pending | Pending | hashes, peak memory, transfer logs |
| NTFS / APFS, removable storage, permission and disk-full | Pending | Pending | Pending | non-overwrite, recovery, unsupported volumes message |
| Native browser profile: Chrome/Edge/Brave/Firefox | Pending | Pending | Pending | register, send, review, cancel, download, unregister |
| TLS/CDN and network interruptions | Pending | Pending | Pending | validator, retry, no credential exposure |
| DPI, zoom, compact layout, keyboard, high contrast | Pending | Pending | Pending | screenshots and manual test log |
| Tray, notifications, explicit credential vault | Pending | Pending | Pending | target platform integration and permission QA |
| Dependency licenses and attribution | Pending | Pending | Pending | Inventory bundled components and verify license files |
| Signed install/update/uninstall | Pending | Pending | Pending | signed binaries, Windows signing, macOS signing/notarization, rollback |

Windows ARM64 is a proposed separate target; do not claim support without native packaging and testing. The smoke report records the actual architecture and OS. macOS 13 and Windows ARM64 need separate devices. Do not publish or advertise these as supported yet.

## Build on a native machine

1. Extract the source into a dedicated folder. Use a virtual environment, Python 3.12 with Tkinter, and an authorized network connection to install PyInstaller 6.12.0. Run `python -m pip install pyinstaller==6.12.0 -r requirements-desktop.txt`. Do not disable Gatekeeper, Windows Defender, or browser policies.
2. Run required automated suites: engine, batch, schedule, brand, smart, browser, groups, release. Run desktop tests in an interactive session. `python -m unittest discover -s tests -p test_release.py -v` includes crash injection against local fixtures, not user data.
3. Run `python tools/build_preview.py` then `python tools/smoke_preview.py`. If build or smoke fails, stop; retain logs. The smoke creates a temporary library and passes an invalid frame to the host without browser registration. It does not test full browser handoff.
4. Verify the generated app and host remain in their original folders. Inspect the actual native icon and application launch. Use `docs/BROWSER_SETUP.md` / `dist/browser-integration/BROWSER_SETUP.md` to register only the intended test browser. Test uninstall by removing the exact registration first.
5. Record checksums of artifacts. Do not distribute unsigned previews as final installers. After native gates, implement and validate installer/uninstaller and signing with the product owner's certificate/developer account. No certificate or signing credential is included here.

## Release-critical caveats

- Recovery journal covers process interruption around publication. Actual power loss, controller caches, database disk-full and cross-filesystem/unsupported hard-link cases still need hardware/native testing. Startup recovery can hash a large file synchronously; no guarantee of instant startup.
- The reference implementation is Python/Tkinter, not the planned Rust/Tauri product. Check tray behavior, OS credential storage, recurring schedules and update consent on client devices. Safari remains unsupported. No public beta until native acceptance.

## Release-engineering update

Use the native preview workflow for Windows x64, macOS 26 ARM64 and macOS 15 Intel. Verify the SHA-256 manifest and package report from each job. Check the separate macOS capture workflow on the same commit. Edge, Brave and Firefox must each pass acceptance, fallback and manual cancellation. The test uses the packaged console host and a temporary extension with download permission pre-granted. Test permission prompts and the installed desktop UI separately on a clean profile. Preserve the evidence before artifacts expire.
