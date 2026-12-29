# Hướng dẫn chi tiết cho VietFetch 0.9.0 RC2

[Chạy từ mã nguồn](../../README.vi.md) · [English](../../README.md)

Các bước dùng DMG dưới đây dành cho người kiểm thử đã có gói dựng trên máy Mac. Bản mã nguồn không kèm bộ cài.

## Cài đặt trên macOS

Chọn DMG có đuôi `arm64.dmg` cho Apple Silicon hoặc `x86_64.dmg` cho Intel. Sao chép cả thư mục **VietFetch Preview** vào Applications để giữ ứng dụng, bộ kết nối và tiện ích cùng nhau. Đây là bản thử nghiệm chưa được Apple công chứng. Giữ nguyên thiết lập Gatekeeper.

Khi nâng cấp từ 0.8, thoát ứng dụng và sao lưu thư mục `~/Library/Application Support/FlowDown` cùng các phần tải dở. Giữ đường dẫn thư viện cũ. Nếu di chuyển bộ kết nối, gỡ đăng ký cũ trước khi [đăng ký lại trình duyệt](../BROWSER_SETUP.md). Chỉ các URL đã được người dùng cho phép lưu mới có thể tự khôi phục từ kho bảo mật.

VietFetch (trước đây là FlowDown) là ứng dụng quản lý tải xuống local-first lấy nghiệp vụ Nexonic Download Manager làm tham chiếu. Đây là mã nguồn chạy thật, không phải bản cài đặt chính thức. Không có tài khoản, dịch vụ backend hoặc telemetry riêng. Chỉ sử dụng để tải tài nguyên được phép truy cập và lưu.

## Chạy thử trên Windows/macOS

Yêu cầu Python 3.10 trở lên có Tkinter (khuyến nghị Python 3.12). Cài Python từ nguồn chính thức nếu chưa có. Không cần cài thư viện Python bổ sung để chạy engine/app. Kiểm tra Tkinter bằng `python -m tkinter` hoặc `python3 -m tkinter`.

**Windows**: giải nén toàn bộ ZIP, mở thư mục mã nguồn, chạy `run_windows.cmd` hoặc trong PowerShell chạy:

```powershell
py -3 -m vietfetch
```

**macOS**: mở Terminal tại thư mục đã giải nén và chạy:

```bash
python3 -m vietfetch
```

Có thể chạy `run_macos.command` nếu file có quyền thực thi. Không cần tắt Gatekeeper hay thay đổi thiết lập bảo mật hệ thống. Bộ mã nguồn chưa được chạy trực tiếp trên Windows/macOS trong lần nghiệm thu này.

Có thể đặt thư mục dữ liệu riêng khi thử nghiệm:

```bash
python3 -m vietfetch --data-dir ./test-library --lang en --theme dark
```

## Tải file thật

1. Nhấn **Thêm URL**, nhập URL HTTP(S) trực tiếp và chọn file đích chưa tồn tại.
2. Nếu có SHA-256 chính thức của nguồn cung cấp, nhập vào ô checksum. Mặc định 4 kết nối; có thể điều chỉnh 1–16. Số kết nối thực tế phụ thuộc máy chủ. Chọn giới hạn tốc độ KiB/s nếu cần.
3. Nhấn **Thêm và tải**. Ứng dụng tự xếp hàng, tối đa 3 tác vụ và 1 tác vụ cùng hostname. Nếu máy chủ không có HTTP Range và strong ETag đáng tin cậy, chuyển sang tải một luồng.
4. Pause/Resume giữ phần phân đoạn đã checkpoint; khi đóng ứng dụng, URL phải nhập lại. Nếu không hỗ trợ Range đáng tin cậy, resume sẽ tải lại từ byte đầu sau cảnh báo. File hoàn tất chỉ xuất hiện khi engine xác minh điều kiện và tạo đích an toàn.
5. Tải hàng loạt: mỗi dòng một URL, hoặc ví dụ `https://example.org/file[01-10].zip`. Xem trước danh sách và tên file rồi mới xác nhận (tối đa 100 URL).

**Xóa bản ghi** xóa metadata và phần tải dở của VietFetch, sau khi xác nhận. Không xóa file đã hoàn tất. Không có chức năng chạy tự động file tải xuống. Để tránh ghép nhầm nội dung, khi URL hiệu lực thay đổi, bản này chỉ cho phép giữ phân đoạn nếu đã cung cấp SHA-256 tin cậy từ đầu, đồng thời các validator khác vẫn khớp.

## Hẹn giờ tải

1. Thêm URL với **Tải sau** để không tải ngay. Chọn lượt tải và nhấn **Hẹn giờ**.
2. Nhập thời gian bắt đầu và thời gian dừng tùy chọn. Dùng định dạng `YYYY-MM-DD HH:MM+07:00` (Việt Nam), hoặc giữ offset hệ thống được điền sẵn. Mốc dừng phải sau mốc bắt đầu. Thời gian được lưu theo epoch và hiển thị theo múi giờ hệ thống.
3. Nhấn **Lưu lịch**. Mục **Đã hẹn giờ** hiển thị các lượt chưa đến giờ; cửa sổ chi tiết hiển thị khung giờ. Khi đến giờ, lượt tải đi qua các giới hạn hàng đợi hiện có. Nếu hết giờ khi còn chờ, không khởi chạy lượt đó.
4. Khi đến mốc dừng trong lúc tải, engine tạm dừng hợp tác, giữ phần checkpoint đã xác minh. Mạng bị treo có thể làm thời điểm dừng trễ (timeout socket 15 giây, không phải hard deadline). Nếu đã bắt đầu xác minh cuối, cho phép xác minh hoàn tất. Với server không hỗ trợ range tin cậy, lần tải tiếp theo vẫn phải bắt đầu từ đầu.
5. Có thể **Hủy lịch** trong hộp thoại (kể cả lịch cũ sau khởi động lại), hoặc **Tiếp tục / Thử lại** để bỏ lịch và tải ngay. VietFetch không tự đánh thức máy đang ngủ.
6. VietFetch phải đang chạy. Lịch đang chờ có thể khôi phục nếu bạn đã lưu URL trong kho hệ điều hành và bật khôi phục. Nếu không, nhập lại URL và xác nhận lịch mới.

## Smart Download (v0.5)

- **Cài đặt tải / Download settings:** đặt tổng tốc độ KiB/s (0 = không giới hạn) và số lần tự thử lại (0–5, mặc định 2). Các thiết lập lưu vào SQLite. Giới hạn chung dùng một token bucket cho dữ liệu đọc từ socket trước khi ghi xuống file; đây không phải hard cap lưu lượng trên dây (TCP, HTTP headers, buffering và probe không được giới hạn tuyệt đối). Giới hạn theo file vẫn áp dụng. Thay đổi giới hạn chung có hiệu lực với lượt đang chạy; tắt retry hủy các lần thử tự động đang chờ vượt budget mới.
- Retry áp dụng cho lỗi kết nối/đọc tạm thời, response thiếu dữ liệu, HTTP 408/429/500/502/503/504; không áp dụng cho lỗi chứng chỉ TLS, link cần gia hạn, checksum, range/ETag không hợp lệ, file trùng, lỗi đĩa. Mỗi lần retry probe lại và kiểm tra checkpoint; giảm số worker phân đoạn theo số lần thử. Backoff 1, 2, 4, 8, 16 giây, kéo dài theo Retry-After nếu có. Không tự retry khi yêu cầu chờ quá 300 giây. Host cooldown trong phiên áp dụng cho hostname nguồn (không phải IP/CDN sau redirect), kể cả manual resume trong cùng phiên. Cooldown không lưu qua khởi động lại; URL vẫn phải nhập lại. Không tự chạy ngoài lịch tải.
- **Nhóm / Ưu tiên:** chọn một lượt tải, đặt nhóm tùy ý (tối đa 40 ký tự) và ưu tiên thấp/bình thường/cao. Dùng bộ lọc nhóm trên danh sách; hàng đợi chọn ưu tiên cao trước, cùng ưu tiên theo thứ tự tạo. Không gián đoạn lượt đang tải; không có lịch lặp hoặc hạn mức riêng từng nhóm.
- Retry của tài nguyên không hỗ trợ range bắt đầu lại từ byte đầu. Không tự ghép dữ liệu khác phiên bản. Nếu không có SHA-256 tin cậy thì kiểm tra digest không xác thực nguồn.

## Browser Integration (v0.6)

Hỗ trợ gửi thủ công và tự động bắt lượt tải khi người dùng cấp quyền. VietFetch luôn chờ xác nhận. Xem hướng dẫn đầy đủ cho Chrome, Edge, Brave, Firefox và cách gỡ đăng ký tại [docs/BROWSER_SETUP.md](../BROWSER_SETUP.md).

- Chạy VietFetch với thư mục dữ liệu mặc định khi thử native host. Mở **Trình duyệt → Bật tiếp nhận**. Mặc định tắt, có tùy chọn bật khi mở ứng dụng; đóng ứng dụng sẽ hủy session và các link chưa xác nhận. Không tự mở ứng dụng từ tiện ích.
- Tiện ích Chromium (Manifest V3) trong `browser/chromium/`, Firefox (Manifest V2 preview) trong `browser/firefox/`. Tiện ích dùng `nativeMessaging`, `contextMenus`, `activeTab` và thêm `scripting` trên Chromium để tìm liên kết khi mở tiện ích. Quyền tùy chọn `downloads` dùng cho chế độ tự động bắt lượt tải. Không yêu cầu quyền cookies hay quyền đọc mọi trang thường trực. Không truyền header đăng nhập. Chỉ dùng link HTTP(S) trực tiếp mà bạn có quyền tải. Link yêu cầu cookie/OAuth không được hỗ trợ.
- Native host sử dụng stdio có frame JSON; app sử dụng Unix domain socket hoặc Windows named pipe. Không mở HTTP server. Mỗi phiên có token ngẫu nhiên, hàng chờ tối đa 8 yêu cầu, không đưa URL vào DB cho đến khi xác nhận (engine chỉ lưu origin/hash, không lưu URL đầy đủ). Chọn nơi lưu và xác nhận trước khi VietFetch gửi yêu cầu tải. Trình duyệt có thể đã nhận một phần dữ liệu. Đây là biện pháp kiểm soát ở biên tài khoản OS, không phải sandbox chống chương trình độc hại đang chạy dưới chính tài khoản của bạn.
- **Kiểm thử bắt lượt tải trên Linux**. [Kết quả thử chấp nhận, từ chối và hủy thủ công](https://github.com/vietvanai/vietfetch/actions/runs/52136032941) trên Chrome for Testing, Edge, Brave và Firefox. Bài thử dùng hồ sơ tạm, cấp trước quyền tải xuống trong bản sao tiện ích và tự động trả lời thay cho hộp thoại. Chưa nghiệm thu thao tác cấp quyền, giao diện desktop hay đăng ký trên Windows và macOS.

## Smart Library (v0.7)

- Dùng bộ lọc **Mọi loại file** để xem tài liệu, hình ảnh, video, âm thanh, file nén, ứng dụng hoặc loại khác; phân loại theo đuôi tên file đích (không kiểm tra MIME/nội dung, không di chuyển file). Có thể kết hợp tìm kiếm, trạng thái và nhóm. Sau khi thêm file mới, các bộ lọc được đặt lại để thấy lượt tải vừa thêm.
- Chọn nhóm cụ thể (kể cả Chưa phân nhóm) rồi nhấn **Thao tác nhóm**. Hộp thoại hiển thị số file và phạm vi toàn bộ nhóm, kể cả file bị ẩn bởi bộ lọc. Xác nhận riêng trước mỗi lệnh. Dừng nhóm tạm dừng queued/scheduled/retry/active và hủy các lịch một lần tương ứng; không ngắt xác minh cuối. Tiếp tục nhóm chỉ khởi chạy các file paused có URL trong phiên, không có lịch riêng và không cần tải lại dữ liệu single-mode; các lỗi, file cần URL và file cần xem lại được đếm riêng. Lệnh là thao tác trên ảnh chụp nhóm hiện tại, không khóa nhóm lâu dài. Các file mới thêm sau đó không tự chịu lệnh cũ. Lịch lặp theo nhóm chưa có.
- Bảo vệ IPC Unix: deadline 1 giây cho toàn khung nhận tại app, 2 giây cho toàn khung phản hồi tại host; từ chối kích thước không hợp lệ. Windows named pipe vẫn dùng cơ chế poll/recv cũ và cần nghiệm thu native. Không cam kết chống mọi tấn công từ tiến trình cùng tài khoản hoặc giới hạn thời gian kết nối/ghi pipe toàn diện.
- Cải thiện bố cục cửa sổ tối thiểu 1000×650, giữ panel chi tiết, điều hướng và nút ngôn ngữ; bảng có thanh cuộn ngang khi thiếu chiều rộng.

## Release Hardening (v0.8)

- Trước khi xuất file đích, engine lưu SHA-256 và số byte của file ghép đã xác minh vào SQLite. Nếu tiến trình bị dừng ngay sau thao tác tạo hard link nhưng trước khi cập nhật `completed`, khi mở lại, engine chỉ khôi phục trạng thái hoàn tất khi file đích và `final.tmp` là cùng file thường (không phải symlink), dung lượng và SHA-256 khớp nhật ký. Không tự tạo/ghi đè file đích lúc khởi động. Nếu danh tính không chắc chắn, dữ liệu được giữ và cần xử lý thủ công. Việc băm lại file lớn có thể làm khởi động chậm.
- Kiểm tra dung lượng trước khi tải file biết kích thước và trước khi ghép file (kể cả không biết kích thước ban đầu); phân biệt lỗi thiếu dung lượng/quota và lỗi quyền ghi. Không tự thử lại lỗi ổ đĩa. Một lỗi ở đĩa chứa chính SQLite có thể ngăn cập nhật trạng thái; chưa kiểm định toàn diện tình huống đó. File tải đơn không có resume đáng tin cậy vẫn phải tải lại từ đầu.
- File staging cũ được gỡ liên kết rồi tạo độc quyền, tránh truncate inode của file khác còn có hard link. Không ghi đè file hoàn tất. Filesystem không hỗ trợ hard link vẫn không được hỗ trợ cho xuất file.
- Mã nguồn đã chạy 108/108 bài kiểm thử trên Linux; thêm kiểm tra nâng cấp trực tiếp từ v0.7 và smoke test khởi chạy UI độc lập. Tải thật fixture 128 MiB qua HTTP cục bộ, thử dừng tiến trình trước/sau xuất file, mô phỏng hết dung lượng bằng fault injection. Chưa thử ổ đĩa vật lý đầy hay file nhiều GiB/TiB.

## Nâng cấp v0.7 lên v0.8

Thoát ứng dụng trước khi sao lưu SQLite, file WAL/SHM nếu có và thư mục tải dở. Chạy v0.8 với đúng data-dir cũ. Migration chỉ thêm hai cột nullable `publish_hash`, `publish_size`; không đổi ID, đường dẫn đích hay định dạng checkpoint. Không chạy song song hoặc hạ phiên bản trên thư viện đã nâng cấp khi chưa khôi phục bản sao lưu. Handoff cần đăng ký lại nếu đã chuyển vị trí source/host (gỡ đăng ký bản cũ trước). Các file chưa hoàn tất vẫn cần xác nhận lại URL, trừ trường hợp file đã được xuất và nhật ký mới chứng minh an toàn. File đã kẹt từ phiên bản cũ trước khi có nhật ký không được tự nhận hoàn tất.

## Nâng cấp v0.6 lên v0.7

Thoát ứng dụng an toàn và sao lưu thư viện/checkpoint trước khi nâng cấp. Không đổi schema SQLite, ID, đường dẫn dữ liệu hoặc checkpoint. Dùng đúng data-dir cũ, không chạy đồng thời hai phiên bản. URL chưa hoàn tất vẫn cần nhập lại sau restart. Nếu đã đăng ký native host bằng mã nguồn v0.6, thực hiện gỡ đăng ký cũ và đăng ký lại v0.7 theo docs/BROWSER_SETUP.md; không ghi đè cấu hình xung đột. 98 kiểm thử pass theo từng bộ trên Linux, chưa có kiểm thử chuyển đổi trực tiếp trên Windows/macOS.

## Nâng cấp v0.5 lên v0.6

Đóng v0.5 an toàn và sao lưu thư viện/checkpoint như trước. v0.6 không thay đổi schema tải xuống, ID, thư mục dữ liệu `FlowDown` hay checkpoint. Chạy với đúng data-dir trước đây. Khi dùng tích hợp trình duyệt, host mặc định tìm thư viện mặc định của OS; phiên dùng `--data-dir` khác sẽ không nhận link từ host mặc định. URL vẫn cần nhập lại sau khi restart; không dùng song song hai phiên bản. Mã nguồn v0.6 chưa được kiểm tra chuyển đổi trực tiếp trên Windows/macOS.

## Nâng cấp v0.4 lên v0.5

Thoát v0.4 an toàn và sao lưu SQLite (gồm WAL/SHM nếu có), thư mục tải dở `.flowdown-*` và dữ liệu quan trọng. Chạy v0.5 với đúng data-dir đã dùng. Migration thêm `retry_at`, `retry_count`, `priority`, `queue_name` và bảng `settings`, không đổi ID/đường dẫn đích/checkpoint. Tác vụ chưa hoàn tất vẫn yêu cầu nhập lại URL. Không dùng đồng thời hai phiên bản, không mở thư viện đã nâng cấp bằng phiên bản cũ nếu chưa khôi phục bản sao lưu.

## Nâng cấp từ FlowDown v0.3

Đóng FlowDown an toàn trước khi mở VietFetch. Sao lưu `library.sqlite3` và các file liên quan trong thư mục dữ liệu, cùng thư mục `.flowdown-*` cạnh file đích. VietFetch v0.4 giữ nguyên đường dẫn dữ liệu mặc định: `%LOCALAPPDATA%/FlowDown` (Windows), `~/Library/Application Support/FlowDown` (macOS), `$XDG_DATA_HOME/FlowDown` hoặc `~/.local/share/FlowDown` (Linux). Nếu trước đây dùng `--data-dir`, tiếp tục truyền đúng đường dẫn cũ. Giữ nguyên ID, schema và đường dẫn checkpoint; không tạo thư viện mới chỉ vì đổi tên. Không chạy đồng thời hai phiên bản; URL riêng vẫn cần nhập lại để resume. Tên module `flowdown` tiếp tục hỗ trợ tương thích; lệnh mới là `python -m vietfetch`.

Bản v0.4 tập trung nhận diện: logo SVG/PNG, icon Windows/macOS, theme sáng/tối và cấu hình đóng gói mang tên VietFetch. Global cap và adaptive retry đã được thêm ở v0.5; browser handoff đã có mã nguồn thử nghiệm ở v0.6. Bộ logo nằm trong `branding/`; xem hướng dẫn tại `branding/GUIDELINES.md`.

## Lịch sử nâng cấp từ v0.2

Đóng v0.2 an toàn. Sao lưu thư mục dữ liệu ứng dụng và các thư mục `.flowdown-*` cạnh file đích, rồi chạy v0.3 với cùng `--data-dir` (hoặc mặc định tương ứng hệ điều hành). Migration chỉ thêm hai cột nullable `scheduled_at` và `stop_at`, không thay ID, đích, checksum hoặc checkpoint. Lượt chưa xong yêu cầu nhập lại URL như trước. Không chạy đồng thời hai phiên bản trên cùng thư viện; không dùng v0.2 để điều khiển lịch đã đặt bằng v0.3. Bản sao lưu có thể chứa đường dẫn và tên file cá nhân; không chia sẻ tùy tiện.

## Kiểm thử

```bash
python3 tools/run_release_tests.py
python3 -m unittest discover -s tests -p test_ui.py -v
# Linux trên máy không có màn hình, dùng Xvfb cho phần giao diện
xvfb-run -a python3 -m unittest discover -s tests -p test_ui.py -v
```

Báo cáo lưu trữ của các phiên bản cũ: `docs/QA_REPORT.md`, `docs/qa/test_results_v08.txt`. Báo cáo v0.2 được giữ riêng để truy vết. Screenshot trong `docs/qa/` là ứng dụng chạy thật với fixture cục bộ, không phải ảnh sản phẩm Windows/macOS.

## Đóng gói thử nghiệm (trên máy đích)

```bash
python3 -m venv .venv
# macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1 (nếu chính sách máy cho phép)
python -m pip install pyinstaller==6.12.0 -r requirements-desktop.txt
python tools/build_preview.py
python tools/smoke_preview.py
```

Nếu không kích hoạt virtual environment, gọi trực tiếp `.venv/bin/python` trên macOS hoặc `.venv\Scripts\python.exe` trên Windows. PyInstaller tạo thư mục ứng dụng hoặc `.app` trên nền tảng tương ứng và thư mục console host `dist/VietFetchHost`; cần giữ tất cả thư viện trong thư mục dist. Workflow `.github/workflows/native-preview.yml` chạy khi cập nhật nhánh `main` hoặc khi được kích hoạt thủ công trên runner Windows/macOS. Windows đóng gói EXE, MSI và ZIP portable. MSI dùng WiX 5 và cài theo máy. macOS tạo DMG riêng cho Intel và Apple Silicon. Khi build thủ công, cài các gói desktop bằng `python -m pip install -r requirements-desktop.txt`. Trên macOS, PyInstaller tạo icon của app từ PNG logo A. Bước kiểm tra binary và host bắt buộc thành công trước upload. Gói `dist/browser-integration` đi kèm source extension và công cụ đăng ký (cần Python, chạy thủ công). Xem [checklist nghiệm thu](../RELEASE_CHECKLIST.md). Trạng thái build và kiểm thử gói được ghi trên GitHub Actions. Các gói preview trong workflow này chưa được ký. Không phân phối bản unsigned làm sản phẩm chính thức.

Để kiểm tra source trong thư viện tạm, không mở dữ liệu cá nhân:

```bash
python -m vietfetch --smoke-test ./new-smoke-report.json
```

Đường dẫn report phải chưa tồn tại; cần môi trường có màn hình Tkinter. Trên Linux headless dùng `xvfb-run -a` trước lệnh. Đây là kiểm tra UI/assets/SQLite, không thay thế kiểm thử tải file hoặc browser E2E.

## Hạn chế / quyết định kỹ thuật

- Bản tham chiếu Python/Tkinter được chọn vì môi trường triển khai chưa có Rust/Cargo. Mục tiêu sản phẩm cuối vẫn là Tauri 2 + Rust + React như đặc tả v0.1, cần port engine và tái chạy bộ kiểm thử tương đương.
- **Ứng dụng → Kiểm tra bản cập nhật** kiểm tra các bản phát hành của VietFetch trên GitHub. Có thể bật kiểm tra khi mở ứng dụng. Khi có phiên bản mới, VietFetch hỏi trước khi mở trang phát hành.
- Trên Windows/macOS, chọn một lượt tải rồi mở **Ứng dụng → URL đã lưu bảo mật** để lưu URL hiện tại trong Credential Manager hoặc Keychain. Có thể dùng URL đã lưu để tải tiếp sau khi mở lại ứng dụng, hoặc xóa URL khỏi kho. VietFetch chỉ đọc URL đã lưu khi bạn chọn tải tiếp bằng URL đó.
- Chỉ URL HTTP(S) trực tiếp, không cookie, OAuth, proxy tùy chỉnh, media/torrent. Tiện ích có chế độ bắt lượt tải HTTP(S) mới khi được cấp quyền. Có thể hẹn giờ một lần, hằng ngày hoặc hằng tuần cho các dòng đã chọn; thao tác hàng loạt theo nhóm đã có từ 0.7. Retry/backoff và giới hạn tổng dữ liệu ghi đã triển khai; giới hạn mạng cấp hệ điều hành, cooldown qua restart còn pending.
- URL đầy đủ không ghi vào SQLite; origin rút gọn, hash của URL hiệu lực và ETag được lưu để đối chiếu. Không dùng đây như kho thông tin bí mật, vì metadata, tên file và đường dẫn vẫn lưu cục bộ. Nếu chưa lưu nguồn bảo mật, bạn cần nhập URL lại sau khi khởi động.
- Dữ liệu phân đoạn lưu gần file đích trong thư mục ẩn `.flowdown-ID`; ghép file cần gần gấp đôi dung lượng. Tạo file đích bằng hard link no-clobber trên cùng filesystem; filesystem không hỗ trợ hard link (một số FAT/exFAT/network volume) bị từ chối thay vì ghi đè. Không phải giải pháp phát hành cuối.
- Không có SHA-256 từ nguồn tin cậy thì digest tự tính không chứng minh tính xác thực nguồn. Trường hợp response không khai báo độ dài, thành công dựa trên kết thúc HTTP hợp lệ, không phải xác minh độ dài độc lập.
- UI có song ngữ cơ bản; thông báo lỗi engine và một số nhãn vẫn là English. VietFetch lưu ngôn ngữ và giao diện theo từng thư mục dữ liệu khi bạn đổi bằng nút trong ứng dụng. Các cờ `--lang` và `--theme` chỉ áp dụng cho lần chạy hiện tại. Trên Windows và macOS, chọn **Ứng dụng → Thu vào khay hệ thống** để ẩn cửa sổ và giữ các lượt tải đang chạy. Dùng **Mở VietFetch** hoặc **Thoát VietFetch** từ biểu tượng khay. Khả năng truy cập kiểm thử bằng screen reader thật, adaptive scaling hoàn chỉnh hoặc virtualization cho hàng nghìn bản ghi.
- Dùng để thử nghiệm trên dữ liệu không quan trọng trước. Không xóa thư mục tải dở thủ công khi ứng dụng đang tải.

## Native preview CI handover

Xem [quy trình đóng gói trên GitHub](../GITHUB_RELEASE_SETUP.md) và [danh sách kiểm tra trước khi phát hành](../RELEASE_CHECKLIST.md).

## Giao diện 0.9.0

- Mặc định, bảng tự chọn số cột theo chiều rộng cửa sổ. Bấm **Đủ cột** để cuộn ngang xem cả 13 cột, hoặc **Vừa cửa sổ** để quay lại. Bấm **Chi tiết** để ẩn hoặc hiện bảng bên phải.
- Thanh dưới tính tốc độ và tiến độ theo các tệp đang hiển thị. Khi chọn nhiều dòng, bảng bên phải tính riêng tổng số byte của các dòng đã chọn. Nếu còn tệp chưa biết kích thước, VietFetch chỉ hiện dung lượng đã tải.

- Nhấn Ctrl+F (⌘F trên macOS) để tìm tên tệp. Nhấn Esc trong ô tìm kiếm để xóa các bộ lọc.
- Nhấp tiêu đề cột để sắp tăng, giảm rồi trở về thứ tự ban đầu. Giá trị chưa biết luôn ở cuối. Nút **Chi tiết** giúp mở rộng bảng trên màn hình nhỏ.
- Nhấp phải một dòng để xem thao tác khả dụng. Khi bảng có tiêu điểm, phím cách tạm dừng hoặc tiếp tục, Delete yêu cầu xác nhận xóa. Nhấp đúp lượt đã tải xong để mở thư mục chứa tệp.
- Trong **Thêm URL**, nút **Dán URL** chỉ đọc bộ nhớ tạm khi bạn nhấn. Chọn **Tải ngay** hoặc **Tải sau**.
- Chọn **Tất cả nhóm → Thao tác tất cả** để dừng hoặc tiếp tục trên toàn thư viện, bao gồm lượt bị ẩn. Dừng sẽ hủy lịch của các lượt bị dừng. Tiếp tục bỏ qua các lượt cần URL mới, cần tải lại từ đầu hoặc cần xem xét lỗi.
- Tiện ích Chromium và Firefox dùng tiếng Việt. Ứng dụng vẫn hỗ trợ chuyển sang tiếng Anh.

### Theo dõi từng lượt tải

Thanh công cụ phía trên danh sách có tám thao tác. Chọn một dòng và nhấn **Tiến trình** hoặc Enter để mở cửa sổ theo dõi riêng. Nhấp đúp lượt chưa hoàn tất cũng mở cửa sổ này. Khi thêm một URL bằng **Tải ngay**, cửa sổ tự mở. Tải hàng loạt không tự mở nhiều cửa sổ.

Mỗi cửa sổ theo dõi một lượt tải, kể cả khi bạn lọc danh sách hoặc chọn tệp khác. Đóng cửa sổ tiến trình không dừng tải. Khi đang tải, biểu đồ hiển thị lượng dữ liệu đã nhận của từng đoạn, không phải số kết nối mạng đang mở. Tốc độ là trung bình của lần truyền hiện tại. Nếu máy chủ không cung cấp kích thước, VietFetch hiển thị số byte đã nhận và để trống tỷ lệ cùng thời gian còn lại.

### Chọn nhiều lượt và phân loại tệp

Giữ Ctrl (⌘ trên macOS) hoặc Shift khi chọn nhiều dòng. Ctrl+A (⌘A) trong bảng chọn các dòng đang hiển thị. Dùng **Tạm dừng** hoặc **Tiếp tục** để xử lý các dòng đã chọn sau khi xác nhận. Các thao tác riêng lẻ như xóa bị vô hiệu hóa khi chọn nhiều dòng.

VietFetch gợi ý thư mục con theo phần mở rộng trong Downloads. Bạn có thể sửa nơi lưu trước khi tải. Khi tải hàng loạt, chọn thư mục gốc rồi xem trước đường dẫn. Bỏ chọn **Chia thư mục theo loại tệp** nếu muốn lưu chung. Thư mục con chỉ được tạo khi xác nhận.

### Lập lịch, giới hạn tốc độ và quản lý hàng đợi

- Chọn một hoặc nhiều dòng rồi mở **Hẹn giờ**. Các mốc +5, +15, +30, +60 phút tính từ lúc bấm. Khi chọn nhiều dòng, VietFetch lấy thứ tự hiển thị từ trên xuống. Khoảng cách 0–1.440 phút áp dụng giữa hai lượt liên tiếp. Ví dụ, ba lượt bắt đầu từ 20 giờ với khoảng cách 10 phút sẽ đủ điều kiện chạy lúc 20 giờ, 20 giờ 10 và 20 giờ 20. Giờ dừng chung phải sau thời điểm cuối. Hàng đợi và giới hạn máy chủ vẫn có thể làm lượt tải bắt đầu muộn hơn.
- Lịch chỉ chạy khi ứng dụng mở. Nếu chưa bật khôi phục và lưu URL, cần xác nhận lại lịch sau khi khởi động. Nếu một dòng thiếu nguồn hoặc thời gian không hợp lệ, cả đợt giữ nguyên lịch cũ. Để hủy nhiều lịch, chọn các dòng đã hẹn giờ rồi chọn **Hẹn giờ → Hủy lịch**.
- Mở **Hàng đợi** để chỉnh nhóm, ưu tiên hoặc tốc độ. Khi chọn nhiều dòng, đánh dấu những mục muốn sửa. Mức 512 KiB/s áp dụng riêng cho mỗi lượt được chọn. Nhập 0 để bỏ giới hạn riêng. Giới hạn tổng vẫn áp dụng. Tốc độ được điều tiết trước khi ghi dữ liệu, có thể khác lưu lượng tức thời trên mạng.
- Từ cửa sổ tiến trình, chọn **Đổi giới hạn** để cập nhật khi đang tải. Tốc độ trung bình hiển thị có thể thay đổi chậm hơn mức giới hạn vừa đặt.
- **Đang chờ** xếp theo ưu tiên rồi đến thứ tự tạo, các lượt chờ thử lại ở cuối. **Đã hẹn giờ** xếp theo thời gian bắt đầu. Nhấp tiêu đề cột ba lần để trở về thứ tự mặc định.

### Tải lặp hằng ngày hoặc hằng tuần

Trong **Hẹn giờ → Lặp lại**, chọn **Một lần**, **Hằng ngày** hoặc **Hằng tuần**. Ngày bắt đầu xác định thứ trong tuần. Khoảng lặp cố định là 24 giờ hoặc 7 × 24 giờ. Tại nơi chuyển giờ mùa hè, giờ địa phương có thể thay đổi. Giờ dừng tùy chọn phải nằm trong cùng chu kỳ.

- Khi tải thành công, VietFetch giữ tệp cũ và tạo lịch cho bản tiếp theo trong cùng thư mục, ví dụ `BaoCao-20270105-080000.pdf`. Các bản tích lũy cho đến khi bạn dọn dẹp. Kiểm tra dung lượng trống định kỳ.
- Kỳ sau giữ URL trong bộ nhớ phiên, tên nhóm, mức ưu tiên, giới hạn, số kết nối và mã SHA-256 đã nhập. Với nguồn thay đổi nội dung, mã cũ có thể không khớp. Khi đó VietFetch dừng để bạn kiểm tra.
- Khi hết khung giờ mà tệp chưa xong, kỳ sau tiếp tục lượt đó nếu máy chủ hỗ trợ. VietFetch bỏ qua các kỳ đã lỡ. Nếu URL hết hạn hoặc có lỗi cần xử lý, mở lại **Hẹn giờ** để xác nhận nguồn và lịch.
- Để dừng chuỗi, chọn lượt tiếp theo trong **Đã hẹn giờ → Hẹn giờ → Hủy lịch**. Tạm dừng thủ công cũng hủy lịch. Mỗi bản tải mới có mã riêng. Muốn khôi phục lịch sau khi thoát, hãy lưu URL cho lượt kế tiếp đang chờ.

### Tắt máy khi tải xong

Nhấn **Tắt máy khi tải xong** ở đầu danh sách và xác nhận số lượt. Tùy chọn mặc định tắt, áp dụng một lần cho toàn bộ lượt chưa hoàn tất trong phiên hiện tại, kể cả dòng bị lọc. Không bật được khi có lịch lặp, lượt tạm dừng, thiếu URL hoặc lỗi. Lượt hẹn giờ một lần vẫn được tính.

Khi tất cả lượt đã hoàn tất và các luồng tải đã kết thúc, VietFetch hiện cửa sổ đếm ngược 60 giây. Hãy lưu công việc trong ứng dụng khác. Nhấn **Hủy tắt máy**, Esc hoặc đóng cửa sổ đếm ngược để hủy. Thêm lượt mới, xóa lượt trong danh sách chờ, tạm dừng, phát sinh lỗi cần xử lý hoặc thoát VietFetch cũng hủy yêu cầu. Nếu hộp thoại khác đang mở, bộ đếm chờ đến khi bạn đóng hộp thoại đó.

Ứng dụng gửi yêu cầu tắt máy cho hệ điều hành sau đếm ngược, không tự nâng quyền. Windows, macOS hoặc Linux dùng systemd có thể yêu cầu cấp quyền hoặc từ chối. Sau khi yêu cầu đã gửi, VietFetch không thể thu hồi.

## Khởi động và khôi phục hàng đợi

Trong **Cài đặt tải**, ba tùy chọn độc lập đều mặc định tắt. Nhấn **Lưu** để áp dụng.

- **Mở VietFetch khi đăng nhập máy tính** đăng ký ứng dụng cho tài khoản hiện tại. Windows dùng mục Run của người dùng, macOS dùng LaunchAgent và Linux dùng XDG Autostart. Ứng dụng mở với thư mục dữ liệu đã chọn. Bỏ chọn rồi lưu để gỡ đăng ký trước khi di chuyển ứng dụng. VietFetch không ghi đè mục khởi động có nội dung khác.
- **Khôi phục hàng đợi từ URL đã lưu bảo mật** chỉ áp dụng với các lượt bạn đã chọn **Ứng dụng → URL đã lưu bảo mật → Lưu URL hiện tại**. Khi chạy từ mã nguồn, cài gói tùy chọn bằng `python -m pip install keyring` trong cùng môi trường Python. Linux cần dịch vụ Secret Service đang hoạt động. Với URL đã lưu từ phiên bản cũ, cần lưu lại URL hiện tại để bật khôi phục cho lượt đó.
- **Bật tiếp nhận từ trình duyệt khi mở VietFetch** tạo phiên kết nối mới khi ứng dụng mở. Vẫn cần cài tiện ích và đăng ký chương trình kết nối. Tắt tiếp nhận trong hộp thoại Trình duyệt chỉ tác động phiên hiện tại.

Khi mở lại, VietFetch kiểm tra nguồn đã lưu và phục hồi các lượt đang chờ, đang tải, đang xác minh, đang chờ thử lại hoặc đã hẹn giờ. Tệp tải một luồng có dữ liệu dở, lượt đã tạm dừng thủ công, URL đã thay đổi, kho bị khóa và tệp đích đã tồn tại không tự tải. Kiểm tra mục **Cần xử lý**. Lịch lặp đã hết khung giờ chuyển sang kỳ kế tiếp. Lịch chưa có giờ dừng có thể chạy ngay nếu đã đến giờ. Tùy chọn tắt máy không tự bật lại.

### Gửi nhiều liên kết từ trình duyệt

Mở tiện ích trên trang có tệp, giữ Ctrl/⌘ hoặc Shift để chọn nhiều liên kết và bấm **Kiểm tra … liên kết trong VietFetch**. Kiểm tra nguồn, nơi lưu và tên tệp trước khi xác nhận. Tối đa 100 liên kết mỗi yêu cầu, tổng dung lượng thông điệp tối đa 15.872 byte. Nếu vượt giới hạn, hãy chia nhỏ danh sách. Cập nhật cả tiện ích và chương trình kết nối trước khi sử dụng tính năng này.

### Tự động bắt lượt tải

Bật **Trình duyệt → Bật tiếp nhận** trong VietFetch. Mở tiện ích và chọn **Tự động bắt lượt tải** để cấp quyền quản lý tải xuống. Chọn **Tải ngay**, **Tải sau** hoặc **Dùng trình duyệt** trong vòng 90 giây. Tiện ích chỉ yêu cầu hủy lượt tải gốc khi VietFetch xác nhận đã thêm thành công. Nếu từ chối hoặc mất kết nối, tiện ích yêu cầu trình duyệt tiếp tục.

Xem [hướng dẫn và giới hạn](../BROWSER_SETUP.md). Tiện ích và chương trình kết nối phải cùng hỗ trợ giao thức mới.

## Quy tắc lưu, liên kết trùng và cân bằng phân đoạn

- Mở **Quy tắc thư mục**, nhập tên miền hoặc danh sách đuôi tệp cùng tên thư mục con. Nếu nhập cả hai, tệp phải thỏa cả hai điều kiện. Tên miền bao gồm các miền con. Sắp xếp bằng **Lên** và **Xuống** rồi lưu. Quy tắc đầu tiên khớp sẽ được áp dụng cho đường dẫn tự động và tải hàng loạt có bật phân loại. Đường dẫn tự chọn và tệp đã lưu không thay đổi.
- Khi thêm một liên kết đã có, chọn **Vẫn tạo thêm một bản tải** để xác nhận. Danh sách hàng loạt mặc định bỏ qua liên kết có trong thư viện. VietFetch so sánh dấu vân tay SHA-256 của URL, chuẩn hóa tên máy chủ, cổng mặc định và bỏ phần sau dấu #. Thay đổi truy vấn được coi là liên kết khác. Một số bản ghi cũ chưa có dấu vân tay chỉ có thể đối chiếu nếu từng dò nguồn hoặc lưu URL.
- Khi tải tệp lớn và tốc độ các kết nối không đều, thử bật **Cân bằng phân đoạn**. Máy chủ phải hỗ trợ tải theo khoảng với ETag mạnh. Khi mỗi kết nối dự kiến tải ít nhất 4 MiB, VietFetch chia đôi các phần để luồng rảnh có thể nhận phần tiếp theo. Giới hạn kết nối không đổi. Có thêm yêu cầu HTTP nên tùy chọn này mặc định tắt. Lượt tải đang dở giữ sơ đồ cũ.
- Trong bảng quản lý, tìm theo tên tệp, máy chủ, nhóm hoặc thư mục. Cuộn ngang để xem số byte đã tải, thư mục lưu và ngày thêm. Bấm tiêu đề để sắp xếp.
