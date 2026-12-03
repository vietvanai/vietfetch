# VietFetch Browser Integration 0.8 — Developer preview

## Phạm vi và trạng thái

Đây là mã nguồn thử nghiệm (chưa phải extension đã ký hoặc phát hành store). Chrome/Edge/Brave dùng chung thư mục `browser/chromium` (Manifest V3); Firefox dùng `browser/firefox` (Manifest V2). Hệ điều hành Windows/macOS là mục tiêu, chưa được nghiệm thu trực tiếp. Các lệnh bên dưới là hướng dẫn cài thử thủ công, không yêu cầu admin và không thay đổi chính sách bảo mật trình duyệt/OS. Chỉ tải file bạn có quyền truy cập/lưu. Dùng profile thử nghiệm và tài nguyên không quan trọng.

## 1. Mở ứng dụng desktop

Từ thư mục giải nén, có Python 3.10+ cùng Tkinter: Windows chạy `run_windows.cmd` hoặc `py -3 -m vietfetch`; macOS chạy `python3 -m vietfetch`. Dùng thư mục dữ liệu mặc định (không truyền `--data-dir`) khi thử extension. Mở **Trình duyệt → Bật tiếp nhận → Đóng**. Mỗi lần mở app đều phải bật lại. Khi ứng dụng tắt, host không tự mở app và không giữ URL trên đĩa.

## 2. Nạp tiện ích nguồn trong profile thử nghiệm

| Browser | Trang nạp | Thư mục |
|---|---|---|
| Chrome | `chrome://extensions` | `browser/chromium` |
| Edge | `edge://extensions` | `browser/chromium` |
| Brave | `brave://extensions` | `browser/chromium` |
| Firefox | `about:debugging#/runtime/this-firefox` | `browser/firefox/manifest.json` |

Chromium: bật Developer mode trong profile thử nghiệm, chọn Load unpacked và trỏ tới thư mục; ghi lại ID hiện trên trang Extensions. Public key trong manifest nhằm giữ ID preview nhất quán; không có private signing key trong gói. ID dự kiến `ckkboiobggcfgonlichhndcgfjoghban`. Nếu trình duyệt quản trị hoặc chính sách enterprise không cho nạp extension nguồn, dừng tại đây; không thay đổi policy. Firefox: chọn Load Temporary Add-on và manifest. ID `handoff@vietfetch.local`; Firefox tạm thời có thể gỡ khi restart. Không tắt yêu cầu chữ ký. Safari chưa được hỗ trợ.

## 3. Native host registration

Mỗi browser cần bản ghi native host riêng. Tên: `com.vietfetch.handoff`. Đăng ký dùng manifest allowlist ID cụ thể, không wildcard. Chạy đúng một lệnh tương ứng trình duyệt bạn muốn; lựa chọn `chrome`, `edge`, `brave`, `firefox` (hoặc `chromium` cho Linux preview). Lệnh mặc định chỉ in cấu hình; thêm `--apply` mới ghi file/registry per-user. Kiểm tra đường dẫn trước khi áp dụng. Nếu đã có cấu hình cùng tên khác, công cụ từ chối ghi đè; kiểm tra và gỡ bản cũ thủ công. Không chạy với quyền quản trị.

**macOS source preview** (từ root project; Python phải là interpreter còn tồn tại sau cài):

```bash
python3 tools/register_browser.py chrome
python3 tools/register_browser.py chrome --apply
```

Lệnh tạo launcher shell cố định dưới thư mục data app với đường dẫn Python và `launch_host.py` tuyệt đối. Không di chuyển source sau đăng ký. Nếu dùng console host đã build, có thể truyền `--host /absolute/path/to/VietFetchHost`.

**Windows source preview**: build riêng desktop và console host trên chính Windows; cần PyInstaller. Đừng trỏ native messaging vào EXE GUI (stdout không phù hợp). Chưa build trên Windows trong lần giao này.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.12.0
.\.venv\Scripts\python.exe tools\build_preview.py
py -3 tools\register_browser.py chrome --host .\dist\VietFetchHost\VietFetchHost.exe
py -3 tools\register_browser.py chrome --host .\dist\VietFetchHost\VietFetchHost.exe --apply
```

Giữ nguyên toàn bộ thư mục `dist/VietFetchHost` và thư viện đi kèm, không chuyển riêng EXE. Script ghi manifest riêng dưới thư mục dữ liệu và khóa `HKCU` NativeMessagingHosts trong các registry view; không cần HKLM. Nếu ID Chromium thực tế khác ID trong package, bổ sung `--extension-id <ID 32 ký tự>` vào lệnh preview/apply/remove. Firefox chỉ nhận đúng ID preview đi kèm. Đường dẫn manifest của Brave và Windows Registry thực tế còn cần kiểm tra trên máy đích; không báo PASS khi chỉ có cấu hình dự kiến. Với Chrome/Chromium profile có `--user-data-dir` khác mặc định, cần xác minh vị trí NativeMessagingHosts tương ứng; script dùng đường dẫn mặc định, không sửa các profile tùy ý.

**Gói native preview:** dùng console host có sẵn trong thư mục `VietFetchHost`. Lệnh đầu cho xem cấu hình. Chạy lại với `--apply` để đăng ký cho tài khoản hiện tại. Giữ nguyên thư mục chứa host sau khi đăng ký.

```powershell
.\VietFetchHost\VietFetchHost.exe --register-browser chrome
.\VietFetchHost\VietFetchHost.exe --register-browser chrome --apply
```

```bash
./VietFetchHost/VietFetchHost --register-browser chrome
./VietFetchHost/VietFetchHost --register-browser chrome --apply
```

Để gỡ đăng ký, dùng lại lệnh tương ứng với `--remove --apply` trước khi gỡ hoặc di chuyển gói. Có thể thay `chrome` bằng tên trình duyệt được hỗ trợ. Gói native đã kèm dữ liệu ID của tiện ích và dùng đường dẫn console host đang chạy.

## 4. Sử dụng và QA thủ công

1. Mở popup VietFetch, chọn **Check connection**. App mở và đã bật handoff mới có trạng thái Connected. Nếu chưa bật hoặc host không đăng ký đúng, hiển thị lỗi.
2. Nhập URL HTTP(S) trực tiếp, hoặc nhấp chuột phải một hyperlink → Send link to VietFetch. Không can thiệp trình tải mặc định, không trích xuất cookie, không capture request headers. Một số link yêu cầu phiên đăng nhập sẽ không tải được; không vượt qua kiểm soát truy cập.
3. Trong desktop, kiểm tra URL và chọn đích, có thể nhập SHA-256 kỳ vọng, chọn **Thêm và tải** hoặc **Chỉ thêm**. Cancel không tạo job hay gửi request tải. Kiểm tra kết quả file với checksum nguồn tin cậy nếu có.
4. Thử tắt tiếp nhận; gửi lại URL phải bị từ chối. Đóng app và thử ping; không được tự mở app. Kiểm thử đường dẫn dài, profile khác, link có query, cửa sổ nhỏ, dark mode, macOS Apple Silicon/Intel và Windows x64/arm64 trước phát hành chính thức.

### Phát hiện lượt tải mới trên Chrome, Edge và Brave

Mở popup VietFetch, chọn **Detect new browser downloads** và chấp nhận quyền tùy chọn **Manage your downloads**. Giữ VietFetch mở và bật **Bật tiếp nhận**. Khi trình duyệt bắt đầu một lượt tải HTTP(S) đủ điều kiện, VietFetch có thể mở hộp thoại xem lại. Trình duyệt vẫn tải theo cách bình thường. Chỉ xác nhận trong VietFetch khi bạn muốn tải thêm một bản hoặc đã dừng lượt tải bên trình duyệt. Bỏ chọn tùy chọn để thu hồi quyền.

Trên trang có tệp video hoặc audio trực tiếp, bấm chuột phải trên nội dung rồi chọn **Send media file to VietFetch**. VietFetch vẫn cần URL tệp HTTP(S). Link YouTube và manifest HLS/DASH có thể được gửi bằng menu liên kết hoặc popup. VietFetch mở hộp thoại **Tải video**, cần các công cụ nêu trong README. Nguồn `blob:` vẫn chưa được hỗ trợ.

### Nút tải trên trình phát web (Chromium)

Trên Chrome, Edge hoặc Brave, nạp bản tiện ích mới rồi bật **Hiện nút tải video** trong popup. Chấp nhận quyền đọc trang HTTP(S) và tải lại tab. Trên trang có trình phát HTML5 đủ lớn đang hiển thị, nút **Tải với VietFetch** nằm ở góc trên bên trái của trình phát. Bấm nút rồi xác nhận liên kết trong VietFetch. Quyền này tách biệt với **Phát hiện lượt tải mới**.

Tiện ích đọc DOM để nhận diện video và chỉ gửi URL khi bạn bấm nút. Tính năng dùng URL HTTP(S) của video trực tiếp hoặc URL trang YouTube (video, Shorts, livestream). Với YouTube, khả năng tải vẫn phụ thuộc nguồn và bộ công cụ tải video của ứng dụng. Trình phát trong iframe, chế độ toàn màn hình và nguồn `blob:` khác không có nút. Để tắt, bỏ chọn tùy chọn rồi tải lại tab. Firefox vẫn dùng menu chuột phải và popup.

## 5. Gỡ đăng ký

Tắt handoff trong app, gỡ extension khỏi profile test. Chạy lại đúng lệnh đăng ký (giữ nguyên --host/--extension-id nếu có) và bổ sung `--remove --apply`, ví dụ:

```bash
python3 tools/register_browser.py chrome --remove --apply
```

Trên Windows dùng `--host` như khi đăng ký; thực hiện trước khi xóa host. Công cụ chỉ gỡ manifest/khóa tương ứng khi nội dung khớp, không gỡ browser hay lịch sử tải. Launcher source có thể còn ở data dir để phục vụ các browser khác. Không xóa thư mục FlowDown chứa lịch sử và checkpoint.

## 6. Giới hạn bảo mật

Native host chỉ xử lý ping/offer theo schema, tối đa frame 16 KiB và URL 8 KiB. Kênh app cục bộ có token theo phiên (mode 0600 trên POSIX, socket trong thư mục riêng); Windows sử dụng quyền mặc định của thư mục người dùng/named pipe, chưa audit ACL. Không gửi URL qua command line, không lưu URL vào descriptor phiên. Mỗi request cần xác nhận desktop để tạo job. Quyền cùng tài khoản OS vẫn là trust boundary; chương trình cùng tài khoản có thể đọc file/session token hoặc gây từ chối dịch vụ. IPC Unix có deadline đọc toàn khung từ v0.7; Windows named pipe vẫn cần hardening timeout/ACL, giới hạn thời gian kết nối/ghi và kiểm định native trước phát hành. Không lưu credential trong vault và không hỗ trợ đăng nhập cookie/OAuth. Không cài chương trình bên thứ ba không tin cậy.

## Tài liệu tham chiếu

- Chrome Native Messaging: https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging
- Firefox Native messaging: https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Native_messaging
- Microsoft Edge Native messaging: https://learn.microsoft.com/en-us/microsoft-edge/extensions/developer-guide/native-messaging
