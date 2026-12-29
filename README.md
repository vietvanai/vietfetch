<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="branding/masters/horizontal-dark.png">
    <img src="branding/masters/horizontal-light.png" alt="VietFetch" width="290">
  </picture>
</p>

<p align="center"><strong>A desktop download manager for Windows and macOS</strong><br>
<a href="README.vi.md">Tiếng Việt</a> · <a href="https://vietvanai.github.io/vietfetch/#en">Website</a> · <a href="#run-from-source">Quick start</a> · <a href="https://github.com/vietvanai/vietfetch/releases">Releases</a> · <a href="CONTRIBUTING.md">Contribute</a></p>

[![Source checks](https://github.com/vietvanai/vietfetch/actions/workflows/source-checks.yml/badge.svg?branch=main)](https://github.com/vietvanai/vietfetch/actions/workflows/source-checks.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-07585C)](LICENSE)

Queue direct HTTP(S) links, schedule transfers and see which parts of a file are still downloading. VietFetch keeps the queue on your device. No account or VietFetch cloud service is required.

**[0.9.0 RC2](https://github.com/vietvanai/vietfetch/releases/tag/v0.9.0-rc.2) · Source preview.** Use a separate library for testing. Native packages are still under evaluation. Keep operating system protections enabled.

![VietFetch in English with a queue, speed chart, file types and per-file details](docs/screenshots/en-dark.png)

## Run from source

Download the [source ZIP](https://github.com/vietvanai/vietfetch/releases/download/v0.9.0-rc.2/VietFetch-0.9.0-RC2-source.zip) and verify it against [SHA256SUMS.txt](https://github.com/vietvanai/vietfetch/releases/download/v0.9.0-rc.2/SHA256SUMS.txt). After verification, extract the archive and open a terminal in the folder containing `run_windows.cmd`. The core app needs Python 3.10+ with Tk. We recommend Python 3.12. Close the small Tk test window before starting VietFetch.

On Windows, run `Get-FileHash .\VietFetch-0.9.0-RC2-source.zip -Algorithm SHA256` in the download folder. On macOS, run `shasum -a 256 VietFetch-0.9.0-RC2-source.zip`. Compare the result with the **source.zip** line. Stop if the values differ.

**Windows · PowerShell**

```powershell
py -3.12 -m tkinter
py -3.12 -m vietfetch --lang en --data-dir "$env:LOCALAPPDATA\VietFetch-RC2"
```

**macOS · Terminal**

```sh
python3 -m tkinter
python3 -m vietfetch --lang en --data-dir "$HOME/VietFetch-RC2"
```

The path above keeps this preview separate from the default FlowDown library. To switch languages, use the bottom-left button. For the optional tray and system vault, see the [setup and upgrade notes](docs/guide/setup.md).

## Try one download

1. Choose **Add URL**, paste a direct link you have permission to use and select a new destination file. A small public test file is [this project's license](https://raw.githubusercontent.com/vietvanai/vietfetch/main/LICENSE).
2. Enter the publisher's SHA-256 if available. Choose **Add and download**. Open **Progress** for a breakdown by segment.
3. For a larger file, try **Pause** and **Resume**. Resume depends on server support and a matching file version. A server without reliable range support may require a restart.

| When you want to… | Use |
| --- | --- |
| Download a numbered series | **Batch download** previews up to 100 distinct links. Review the names before confirming. |
| Keep downloads out of working hours | **Schedule** sets a single or repeating window. Leave VietFetch running. |
| Sort incoming files | **Folder rules** matches domains and extensions. Review the suggested destination. |
| Hand off links from a browser | [Optional browser integration](docs/guide/setup.md#browser-handoff) for Chrome, Edge, Brave and Firefox. You confirm transfers on the desktop. |

[Tiếng Việt · Light mode](docs/screenshots/vi-light.png) · [Segment progress](docs/screenshots/segments.png) · [Statistics](docs/screenshots/statistics.png)

The screenshots use sample transfers in a Linux Tk session. Speeds are illustrative. The desktop targets are Windows and macOS.

## Before you upgrade

Exit the application and back up the library and partial downloads. Full links are kept in memory unless you choose to store them in your system vault. File names, paths and transfer metadata stay in the local library. Never paste a private link or a library file into a public issue.

[Installation and recovery](docs/guide/setup.md) · [Changes](CHANGELOG.md) · [Report a problem](https://github.com/vietvanai/vietfetch/issues/new/choose) · [Security](SECURITY.md) · [Release checks](docs/RELEASE_CHECKLIST.md)

Original VietFetch code and documentation are available under the [MIT License](LICENSE). See [distribution notes](NOTICE.md) for third-party components.
