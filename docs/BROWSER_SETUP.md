# Tích hợp trình duyệt VietFetch 0.9.0

## Phạm vi và trạng thái

Đây là mã nguồn thử nghiệm (chưa phải extension đã ký hoặc phát hành store). Chrome/Edge/Brave dùng chung thư mục `browser/chromium` (Manifest V3); Firefox dùng `browser/firefox` (Manifest V2). Hệ điều hành Windows/macOS là mục tiêu, chưa được nghiệm thu trực tiếp. Các lệnh bên dưới là hướng dẫn cài thử thủ công, không yêu cầu admin và không thay đổi chính sách bảo mật trình duyệt/OS. Chỉ tải file bạn có quyền truy cập/lưu. Dùng profile thử nghiệm và tài nguyên không quan trọng.

## Nhận diện liên kết trên tab hiện tại

Tải lại tiện ích sau khi cập nhật và xem quyền mới `activeTab` (cùng `scripting` trên Chromium). Khi bạn mở tiện ích, VietFetch đọc tối đa 5.000 liên kết trong trang chính của tab hiện tại để gợi ý tối đa 100 URL HTTP(S) có thuộc tính tải xuống hoặc đuôi tệp thông dụng. Chọn một mục để điền URL, kiểm tra địa chỉ rồi nhấn **Kiểm tra trong VietFetch**. Chỉ URL bạn gửi được chuyển sang ứng dụng.

### Loại trừ khi bắt link

Mở tiện ích, chọn **Loại trừ khi bắt link**, nhập tên miền hoặc đuôi tệp rồi chọn **Lưu loại trừ**. Ví dụ, `example.org` bao gồm cả `cdn.example.org`. Nhập `pdf, jpg, tar.gz` để trình duyệt tự tải các tệp này. Xóa nội dung cả hai ô và lưu để bỏ mọi quy tắc. Mỗi nhóm hỗ trợ tối đa 100 mục.

Tiện ích đối chiếu địa chỉ tải, địa chỉ sau chuyển hướng và trang giới thiệu nếu trình duyệt cung cấp. Đuôi tệp được kiểm tra theo đường dẫn URL và tên tệp, không xét chuỗi truy vấn. Nếu không đọc được quy tắc hoặc chưa xác định được tên tệp sau khoảng chờ khi lọc theo đuôi, trình duyệt giữ lượt tải. Bạn vẫn có thể gửi thủ công.

Quyền `storage` lưu hai danh sách trong hồ sơ trình duyệt hiện tại. Tiện ích không lưu lịch sử tải hay URL đầy đủ vào danh sách. Quyền quản lý tải xuống vẫn tùy chọn.

### Tự động bắt lượt tải (tùy chọn)

1. Cập nhật đồng thời ứng dụng, chương trình kết nối và tiện ích. Làm theo các bước cài đặt bên dưới rồi bấm **Kiểm tra kết nối** trong tiện ích.
2. Trong VietFetch chọn **Trình duyệt → Bật tiếp nhận**. Có thể bật tiếp nhận mỗi khi mở ứng dụng trong **Cài đặt tải**.
3. Mở tiện ích, bật **Tự động bắt lượt tải** và chấp thuận quyền quản lý tải xuống. Tùy chọn mặc định tắt. Quyền này cho phép tiện ích quan sát các lượt tải mới và điều khiển chúng, không giới hạn ở tab đang mở.
4. Nhấp nút tải trên trang. Khi trình duyệt tạo một lượt tải HTTP(S) đủ điều kiện, tiện ích thử tạm dừng và gửi URL cùng tên tệp sang VietFetch. Trong 90 giây, chọn **Tải ngay** hoặc **Tải sau**. Sau khi ứng dụng thêm thành công, tiện ích yêu cầu hủy chính lượt tải đã tạm dừng. **Tải sau** giữ một bản ghi tạm dừng trong VietFetch.
5. Chọn **Dùng trình duyệt**, đóng cửa sổ hoặc đợi hết giờ để tiếp tục bằng trình duyệt. Nếu ứng dụng không kết nối, hàng chờ đầy hoặc không nhận được xác nhận, tiện ích yêu cầu tiếp tục lượt tải gốc. Nếu biểu tượng hiện dấu !, hãy kiểm tra danh sách tải của trình duyệt.
6. Xử lý hết các hộp thoại chờ rồi bỏ chọn **Tự động bắt lượt tải** để thu hồi quyền. Chế độ gửi liên kết thủ công vẫn hoạt động.

Tiện ích chỉ xem lượt tải mới, không quét lịch sử. Bỏ qua cửa sổ riêng tư, URL chứa tên đăng nhập hoặc mật khẩu, blob, data, lượt tải của tiện ích khác và lượt bị cảnh báo nguy hiểm. Tệp nhỏ có thể hoàn tất trước khi tạm dừng. Máy chủ cần cookie, POST, liên kết một lần hoặc phiên đăng nhập có thể từ chối khi ứng dụng tải lại. Dùng trình duyệt với các nguồn này.

Trình duyệt đã bắt đầu yêu cầu mạng trước lúc tạm dừng. Dữ liệu đã tải trong trình duyệt không được chuyển sang VietFetch. Không tự tiếp tục cùng lượt trong trình duyệt khi đang xác nhận. Nếu mất kết nối đúng lúc ứng dụng đã nhận tệp, hãy kiểm tra cả hai danh sách để tránh tải trùng.

### Gửi nhiều liên kết

Giữ Ctrl/⌘ hoặc Shift để chọn nhiều mục trong danh sách, sau đó gửi cả đợt sang VietFetch. Mỗi đợt có tối đa 100 URL, toàn bộ yêu cầu JSON không quá 15.872 byte. URL trùng được gộp. VietFetch coi mỗi dòng nhận từ trình duyệt là một URL nguyên văn, không mở rộng mẫu số trong ngoặc vuông. Kiểm tra danh sách trước khi xác nhận tải. Nếu chương trình kết nối chưa hỗ trợ gửi nhiều mục, hãy cập nhật cả tiện ích và chương trình kết nối.

## 1. Mở ứng dụng desktop

Từ thư mục giải nén, có Python 3.10+ cùng Tkinter: Windows chạy `run_windows.cmd` hoặc `py -3 -m vietfetch`; macOS chạy `python3 -m vietfetch`. Dùng thư mục dữ liệu mặc định (không truyền `--data-dir`) khi thử extension. Mở **Trình duyệt → Bật tiếp nhận → Đóng**. Để tự kết nối lần sau, bật **Cài đặt tải → Bật tiếp nhận từ trình duyệt khi mở VietFetch**. Khi ứng dụng tắt, host không tự mở app và không giữ URL trên đĩa.

## 2. Nạp tiện ích nguồn trong profile thử nghiệm

| Browser | Trang nạp | Thư mục |
|---|---|---|
| Chrome | `chrome://extensions` | `browser/chromium` |
| Edge | `edge://extensions` | `browser/chromium` |
| Brave | `brave://extensions` | `browser/chromium` |
| Firefox | `about:debugging#/runtime/this-firefox` | `browser/firefox/manifest.json` |

Chromium: bật Developer mode trong profile thử nghiệm, chọn Load unpacked và trỏ tới thư mục; ghi lại ID hiện trên trang Extensions. Public key trong manifest nhằm giữ ID preview nhất quán; không có private signing key trong gói. ID dự kiến `ckkboiobggcfgonlichhndcgfjoghban`. Nếu trình duyệt quản trị hoặc chính sách enterprise không cho nạp extension nguồn, dừng tại đây; không thay đổi policy. Firefox: chọn Load Temporary Add-on và manifest. ID `handoff@vietfetch.local`; Firefox tạm thời có thể gỡ khi restart. Không tắt yêu cầu chữ ký. Safari chưa được hỗ trợ.

## 3. Native host registration

Đăng ký từng trình duyệt bạn sử dụng. Tên: `com.vietfetch.handoff`. Đăng ký dùng manifest allowlist ID cụ thể, không wildcard. Chạy đúng một lệnh tương ứng trình duyệt bạn muốn; lựa chọn `chrome`, `edge`, `brave`, `firefox` (hoặc `chromium` cho Linux preview). Lệnh mặc định chỉ in cấu hình; thêm `--apply` mới ghi file/registry per-user. Kiểm tra đường dẫn trước khi áp dụng. Nếu đã có cấu hình cùng tên khác, công cụ từ chối ghi đè; kiểm tra và gỡ bản cũ thủ công. Không chạy với quyền quản trị.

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

Giữ nguyên toàn bộ thư mục `dist/VietFetchHost` và thư viện đi kèm, không chuyển riêng EXE. Script ghi manifest riêng dưới thư mục dữ liệu và khóa `HKCU` NativeMessagingHosts trong các registry view; không cần HKLM. Nếu ID Chromium thực tế khác ID trong package, bổ sung `--extension-id <ID 32 ký tự>` vào lệnh preview/apply/remove. Firefox chỉ nhận đúng ID preview đi kèm. Trên Windows, kiểm tra kết nối từ chính trình duyệt sau khi đăng ký. Với Chrome/Chromium profile có `--user-data-dir` khác mặc định, cần xác minh vị trí NativeMessagingHosts tương ứng; script dùng đường dẫn mặc định, không sửa các profile tùy ý.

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

### Brave và Chrome trên macOS

Từ thư mục chứa chương trình kết nối, chạy `./VietFetchHost/VietFetchHost --register-browser brave` để xem đường dẫn rồi thêm `--apply` để đăng ký. Brave đọc cấu hình trong `~/Library/Application Support/Google/Chrome/NativeMessagingHosts`. Không cần cài Chrome. Nếu dùng cả hai trình duyệt, đăng ký thêm `chrome` với cùng đường dẫn chương trình và cùng ID tiện ích. Khi gỡ một đăng ký, VietFetch giữ tệp dùng chung cho trình duyệt còn lại. Để dừng tiếp nhận riêng trên một trình duyệt, tắt hoặc gỡ tiện ích trong trình duyệt đó.

Nếu đã đăng ký Brave bằng bản cũ, dùng chương trình cũ với `--register-browser brave --remove --apply` trước khi chuyển sang bản này. Nếu có cấu hình Chrome cũ trỏ đến một chương trình khác, gỡ nó bằng bản đã tạo cấu hình trước khi đăng ký lại.

### Firefox trên macOS

Tiện ích đợi lượt tải bắt đầu nhận dữ liệu trước khi yêu cầu tạm dừng. Tệp nhỏ đã hoàn tất, lượt người dùng tự tạm dừng hoặc lượt chưa nhận được dữ liệu trong khoảng chờ ban đầu sẽ do Firefox xử lý.

## 4. Sử dụng và QA thủ công

1. Mở tiện ích VietFetch, chọn **Kiểm tra kết nối**. Trạng thái **Đã kết nối** xuất hiện khi ứng dụng đang mở và đã bật tiếp nhận. Nếu chưa bật hoặc host không đăng ký đúng, hiển thị lỗi.
2. Nhập URL HTTP(S) trực tiếp, hoặc nhấp chuột phải liên kết rồi chọn **Gửi liên kết đến VietFetch**. Chế độ thủ công giữ nguyên trình tải mặc định, không trích xuất cookie, không capture request headers. Một số link yêu cầu phiên đăng nhập sẽ không tải được; không vượt qua kiểm soát truy cập.
3. Trong desktop, kiểm tra URL và chọn đích, có thể nhập SHA-256 kỳ vọng, chọn **Thêm và tải** hoặc **Chỉ thêm**. Cancel không tạo job hay gửi request tải. Kiểm tra kết quả file với checksum nguồn tin cậy nếu có.
4. Thử tắt tiếp nhận; gửi lại URL phải bị từ chối. Đóng app và thử ping; không được tự mở app. Kiểm thử đường dẫn dài, profile khác, link có query, cửa sổ nhỏ, dark mode, macOS Apple Silicon/Intel và Windows x64/arm64 trước phát hành chính thức.

## 5. Gỡ đăng ký

Tắt handoff trong app, gỡ extension khỏi profile test. Chạy lại đúng lệnh đăng ký (giữ nguyên --host/--extension-id nếu có) và bổ sung `--remove --apply`, ví dụ:

```bash
python3 tools/register_browser.py chrome --remove --apply
```

Trên Windows dùng `--host` như khi đăng ký; thực hiện trước khi xóa host. Công cụ chỉ gỡ manifest/khóa tương ứng khi nội dung khớp, không gỡ browser hay lịch sử tải. Launcher source có thể còn ở data dir để phục vụ các browser khác. Không xóa thư mục FlowDown chứa lịch sử và checkpoint.

## 6. Giới hạn bảo mật

Native host xử lý ping, offer, offer_many và capture theo schema, tối đa frame 16 KiB và URL 8 KiB. Kênh app cục bộ có token theo phiên (mode 0600 trên POSIX, socket trong thư mục riêng); Windows sử dụng quyền mặc định của thư mục người dùng/named pipe, chưa audit ACL. Không gửi URL qua command line, không lưu URL vào descriptor phiên. Mỗi request cần xác nhận desktop để tạo job. Quyền cùng tài khoản OS vẫn là trust boundary; chương trình cùng tài khoản có thể đọc file/session token hoặc gây từ chối dịch vụ. IPC Unix có deadline đọc toàn khung từ v0.7; Windows named pipe vẫn cần hardening timeout/ACL, giới hạn thời gian kết nối/ghi và kiểm định native trước phát hành. Không lưu credential trong vault và không hỗ trợ đăng nhập cookie/OAuth. Không cài chương trình bên thứ ba không tin cậy.

## Tài liệu tham chiếu

- Chrome Native Messaging: https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging
- Firefox Native messaging: https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Native_messaging
- Microsoft Edge Native messaging: https://learn.microsoft.com/en-us/microsoft-edge/extensions/developer-guide/native-messaging

## Kiểm tra quyền tải xuống

Trên hồ sơ thử mới, mở tiện ích, bật **Tự động bắt lượt tải** rồi từ chối cấp quyền. Công tắc phải trở về trạng thái tắt. Tải một tệp kiểm thử và xác nhận chỉ trình duyệt lưu tệp. Sau đó cấp quyền và mở lại tiện ích. Khi một lượt tải đang chờ xác nhận, thử tắt công tắc. Tiện ích phải yêu cầu xử lý lượt đang chờ. Chọn **Dùng trình duyệt**, tắt công tắc và kiểm tra lại bằng một lượt tải mới.

Quy trình **VietFetch optional download permission** kiểm tra chuỗi thao tác này trên Chrome for Testing trong màn hình Linux riêng. Quy trình dùng mã tiện ích nguyên bản và đối chiếu từng byte tệp mẫu. Cần kiểm tra hộp thoại quyền theo từng trình duyệt và hệ điều hành trước khi phát hành.

## Kiểm thử tích hợp trên Linux

Workflow **VietFetch browser capture** chạy bốn trình duyệt tách biệt. Mỗi môi trường dùng thư mục người dùng tạm, bản sao tiện ích đã cấp quyền tải xuống, chương trình kết nối thật và máy chủ HTTP trên địa chỉ loopback. Không dùng hồ sơ cá nhân. Mã kiểm thử tự đưa ra quyết định tại bước xác nhận của ứng dụng.

- Khi nhận tệp, đối chiếu 4 MiB dữ liệu do VietFetch lưu, kiểm tra mã hủy của trình duyệt và kiểm tra không có bản tải trùng.
- Khi từ chối, kiểm tra trình duyệt hoàn tất và đối chiếu nội dung bản lưu.
- Khi hủy ở trình duyệt trong lúc đang chờ, kiểm tra yêu cầu hết hiệu lực và không tạo lượt tải mới.
- Khi đọc nhật ký, cần phân biệt trạng thái tạm dừng có thể tiếp tục của Firefox với lượt đã hủy. Trên các trình duyệt Chromium, cờ tạm dừng có thể vẫn bật sau khi hủy.

Cần kiểm tra riêng trên hồ sơ thử sạch trước khi phát hành. Bật và tắt quyền ngay trong cửa sổ tiện ích, kiểm tra hộp thoại đếm ngược 90 giây, thử tải không hỗ trợ Range, đóng ứng dụng giữa chừng và kiểm tra đăng ký native host trên từng hệ điều hành.

[Kết quả chạy bốn trình duyệt](https://github.com/vietvanai/vietfetch/actions/runs/52136032941) trên Chrome for Testing 159.0.8154.112, Edge 159.0.4402.72, Brave 159.1.101.68 và Firefox 161.0.

### Kiểm tra sau khi khởi động lại trình duyệt

- Công tắc **Tự động bắt lượt tải** đọc quyền tải xuống của hồ sơ hiện tại. Nhấn **Kiểm tra kết nối** để kiểm tra riêng chương trình kết nối và ứng dụng. Trạng thái trên đầu cửa sổ phản ánh lần kiểm tra gần nhất.
- Nếu quyền còn bật nhưng ứng dụng chưa kết nối, mở VietFetch và bật tiếp nhận ở mục **Trình duyệt**. Có thể bật tiếp nhận khi khởi động trong **Cài đặt tải**.
- Bản Firefox nạp tạm qua about:debugging bị gỡ khi thoát. Khi thử lại, nạp cùng tiện ích trong cùng hồ sơ và kiểm tra công tắc. Nếu quyền đã bị thu hồi, cần cấp lại trong Firefox. Không thay đổi yêu cầu chữ ký của trình duyệt.
- GitHub Actions trên macOS 26 kiểm tra thoát ứng dụng, thay đổi PID, trạng thái quyền trước tương tác và tệp tải sau khi mở lại. Edge và Brave dùng cùng đường dẫn tiện ích giải nén. Firefox dùng web-ext nạp lại tiện ích tạm cùng hồ sơ. Kết quả này không xác nhận hành vi của tiện ích cài từ cửa hàng.
