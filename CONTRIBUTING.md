# Contributing to VietFetch

English and Vietnamese reports are welcome. A small reproducible problem is a useful contribution. Start with a fresh test library and a file you may share.

## Report an issue

Search [existing issues](https://github.com/vietvanai/vietfetch/issues) first. Give the version or commit, OS and architecture, Python/Tk versions, language, steps, expected outcome and actual result. For a stalled transfer, include the state and whether the server supports resume. Replace real URLs, paths, user names and files with synthetic examples.

**Security concern?** Use the [private reporting process](SECURITY.md). Never attach a live browser profile, local library or authentication log.

## Make a change

1. Fork the repository and branch from current `main`. Keep each change focused. Explain how it affects existing downloads or saved settings.
2. For a bug, reproduce it in a test before applying the fix. Use temporary directories and loopback HTTP fixtures. Leave the user's default library, browser registrations, credential vault and power settings untouched.
3. Keep English and Vietnamese labels in sync. Check light and dark themes at 1000 × 650 and a larger window. Use synthetic files for screenshots.
4. Run the checks below. State what you ran, what failed and which target platforms you could not test. Update the relevant guide and changelog.
5. Open a pull request. Include only code and assets you have permission to contribute under the project license. Keep third-party notices intact.

## Test from the project root

Use Python 3.12 with Tk, Node.js 22 and a local display. On Windows substitute `py -3.12` for `python3`. Native tests use local interprocess communication. Locked-down containers may block Unix sockets.

```sh
node tests/test_capture.cjs
node tests/test_detect.cjs
python3 tools/run_release_tests.py
python3 -m unittest discover -s tests -p test_ui.py -v
python3 -m unittest discover -s tests -p test_transfer_view.py -v
```

On Linux without a desktop, prefix each of the last two commands with `xvfb-run -a -s "-screen 0 1600x1000x24"`. The suite runner gives each module its own process. The vault round trip needs a disposable, supported native runner. Never trick the checks into running against your personal credentials or installed application.

## Where to start

| Change | Code | Example tests |
| --- | --- | --- |
| HTTP, ranges and recovery | `flowdown/engine.py` | `test_engine.py`, `test_release.py` |
| Desktop and language | `flowdown/app.py`, `flowdown/messages.py` | `test_ui.py`, `test_appearance.py` |
| Browser handoff | `browser/`, `flowdown/browser_bridge.py` | `test_browser.py`, `test_capture.cjs` |
| Release packaging | `tools/`, `packaging/` | `test_packaging.py`, `test_distribution.py` |

## Đóng góp bằng tiếng Việt

Bạn có thể [báo lỗi](https://github.com/vietvanai/vietfetch/issues/new/choose) bằng tiếng Việt. Ghi rõ phiên bản, hệ điều hành, kích thước cửa sổ và các bước tái hiện. Dùng tệp mẫu và che thông tin riêng. Nếu sửa mã, tạo nhánh từ `main`, thêm kiểm thử cho lỗi cũ, kiểm tra cả hai ngôn ngữ và ghi kết quả trong pull request. Đọc [hướng dẫn bảo mật](SECURITY.md) trước khi gửi thông tin nhạy cảm.
