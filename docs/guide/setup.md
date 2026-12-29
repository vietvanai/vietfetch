# Running VietFetch 0.9.0 RC2

[English overview](../../README.md) · [Hướng dẫn tiếng Việt](usage.vi.md) · [Troubleshooting](#troubleshooting)

## Install from source

Use a full source checkout. The desktop imports the legacy `flowdown` package and loads its icons relative to that package. Keep the source tree intact.

1. Install Python 3.12 with Tcl/Tk from [python.org](https://www.python.org/downloads/). On Windows include the Python launcher. Open the extracted folder in a terminal.
2. Confirm Tk works using the command in the [quick start](../../README.md#run-from-source). A small Tk window should open. Close it.
3. Run the app with the separate test library shown there. The basic transfer engine and desktop need only the Python standard library with Tk.
4. For the system tray or secure URL storage, use a virtual environment. These optional dependencies can require OS-specific services. Run the following commands from the same source folder.

### Windows

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.venv\Scripts\python.exe -m vietfetch --lang en --data-dir "$env:LOCALAPPDATA\VietFetch-RC2"
```

### macOS

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-desktop.txt
.venv/bin/python -m vietfetch --lang en --data-dir "$HOME/VietFetch-RC2"
```

Use the virtual environment's Python again on later launches. The convenience launchers use the default library. The desktop can store a URL in Windows Credential Manager or macOS Keychain when you explicitly request it. Use a test file with a public URL for your first transfer.

## Browser handoff

Browser integration is optional. For the initial test, leave automatic capture off.

1. Back up your default library first. The native host and desktop must use the same library. Start the desktop without the isolated `--data-dir` option for the standard registration flow.
2. Load the matching preview extension in a dedicated test profile and note its ID. Chrome, Edge and Brave use `browser/chromium`. Firefox uses `browser/firefox`.
3. Follow the [per-browser instructions and registration preview](../BROWSER_SETUP.md). Review the paths and browser before applying a registration. Grant only the permissions you intend to use.
4. Enable receiving in the desktop, check the connection and send one public HTTP(S) link. Review its destination in VietFetch. Decline the first request to check cancellation, then resend it to test acceptance.
5. Unregister the host before moving the app. Remove the test extension when finished. Keep the host and extension on the same version.

## Upgrade and recovery

Quit VietFetch, including the tray icon. Back up the **entire** library, including SQLite sidecars, and the hidden `.flowdown-*` directories next to unfinished files. Retain the version that last opened the library.

| Platform | Default library |
| --- | --- |
| Windows | `%LOCALAPPDATA%\FlowDown` |
| macOS | `~/Library/Application Support/FlowDown` |
| Linux test desktop | `$XDG_DATA_HOME/FlowDown` or `~/.local/share/FlowDown` |

For a custom library back up the directory you chose. A backup may contain personal information. Keep it private. Test with a fresh library before opening the original. To roll back, quit the newer version and restore the matching library and partial files together. Avoid mixing checkpoints from two versions.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Tk does not open | Check the interpreter path and install Python with Tk. A graphical display is required. |
| Source requested after restart | Re-enter a fresh, authorized URL. Avoid posting it in an issue. |
| File restarts from zero | The server may not support byte ranges or its file validator may have changed. Check the source and expected hash. |
| Destination cannot be used | Choose a new name on a local volume with hard-link support and enough free space for temporary data and assembly. |
| Browser cannot connect | Verify the extension ID, matching library, host path and desktop receiving option. |
| A planned transfer did not run | Check that the app remained open, the URL was available and the time zone was correct. |

[Report a reproducible issue](../../CONTRIBUTING.md) · [Handle private information](../../SECURITY.md)
