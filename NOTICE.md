# VietFetch distribution notes

The MIT license in `LICENSE` covers original VietFetch source code, tests and documentation. Keep the license and copyright notice with copies, including the browser handoff code.

## Attribution

- The early FlowDown specification references the [Nexonic user guide](https://github.com/nexonic-technologies/nexonic-download-manager/blob/main/docs/HELP.md) as a product reference. VietFetch is an independent project. It does not grant rights to the other project's code, marks or materials.
- The VietFetch wordmark uses outlines based on Inter Display ExtraBold. [Inter](https://github.com/rsms/inter) is distributed under the [SIL Open Font License 1.1](https://github.com/rsms/inter/blob/master/LICENSE.txt). The artwork includes outlines, with no Inter font binary. The software license grants no trademark rights or endorsement.
- The Python runtime, Tk, optional Pillow, pystray and keyring libraries and their dependencies keep their own licenses. Packaging uses PyInstaller, Inno Setup or WiX and native operating system tools. A source checkout does not include these distributions.
- Before distributing binaries, inventory the exact bundled dependencies, runtimes and fonts and retain their required notices alongside these files. Preview builds are for testing.

The application does not grant permission to download third-party content. Use files and test servers you are authorized to access.
