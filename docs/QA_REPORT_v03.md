# FlowDown v0.3.0 — Scheduler QA

**Kết luận:** Pre-alpha reference build; đủ điều kiện thử nghiệm nội bộ có kiểm soát trong môi trường Linux, chưa phải bản phát hành Windows/macOS.

## Kết quả thực tế

| Nhóm | Số test | Kết quả |
|---|---:|---|
| Engine, persistence, HTTP integrity (regression) | 23 | PASS |
| Batch download (regression) | 4 | PASS |
| Desktop UI | 4 (3 cũ + 1 mới) | PASS |
| Schedule engine + migration + timezone | 11 mới | PASS |
| Tổng | 42 | PASS |

Command: `xvfb-run -a python3 -m unittest discover -s tests -v`. Raw log: `qa/test_results_v03.txt` (42 tests; all OK). Fixture HTTP cục bộ có file 4,016,000 byte, đối chiếu byte thật và SHA-256, không dùng mock tiến độ. 30 bài regression của v0.2 được giữ nguyên.

## Ca kiểm thử mới

- Chuyển đổi offset UTC và +07:00, round-trip, phân biệt giờ trùng DST bằng offset riêng; từ chối thời gian không offset, ngày/giờ không hợp lệ, start quá khứ, end không sau start.
- Trước giờ bắt đầu không phát sinh HTTP; đến giờ tải file thật và so sánh toàn bộ byte.
- Hủy trước giờ không gửi HTTP; tiếp tục ngay hủy lịch.
- Dừng giữa tải giữ checkpoint, không xuất file dở; resume hoàn tất file đúng.
- Hết cửa sổ trong hàng đợi cùng hostname không khởi chạy muộn.
- Lịch chưa chạy tồn tại sau restart, không tự gửi request; DB không chứa token fixture; nhập URL và lịch mới tải thành công. Hủy lịch đã lưu sau restart không xóa bản ghi.
- Từ chối hẹn giờ cho task đang hoạt động/đã hoàn tất.
- Migration mô phỏng schema 0.2 bằng cách bỏ hai cột mới khỏi fixture SQLite rồi mở bằng Engine 0.3: ID và expected hash được giữ, cột mới được bổ sung. Không thử với database thật của người dùng.
- GUI: lưu lịch, filter Scheduled, hủy lịch; kiểm tra nút lưu nằm trong cửa sổ. Rà soát thủ công ảnh Xvfb tiếng Việt/light và English/dark, chỉnh hộp thoại bớt khoảng trắng, đưa khung giờ lên đầu chi tiết và thêm thanh cuộn.

Ảnh bằng chứng: `qa/v03_scheduler_list_vi.png`, `qa/v03_schedule_dialog_vi.png`, `qa/v03_schedule_dialog_dark_en.png`. Múi giờ UTC và localhost trong ảnh là môi trường fixture, không phải dữ liệu người dùng.

## Giới hạn và gate chưa đạt

- Scheduler áp dụng từng task, một lần, chỉ khi app mở. Không recurring schedules, nhóm queue, chạy nền sau khi quit, đánh thức máy, tác vụ hoàn tất hệ thống. Dừng là cooperative, có thể trễ khi socket bị block; xác minh đang chạy được phép hoàn tất. Không kiểm thử sleep/wake hoặc thay đổi đồng hồ hệ thống ngoài parser offsets.
- Giữ nguyên bảo vệ dữ liệu và các hạn chế của v0.2: secret URL chỉ nằm trong bộ nhớ; link cần xác nhận lại sau restart, resume phân đoạn yêu cầu validator tin cậy; no-clobber dùng hard link; một số filesystem không hỗ trợ. Chưa có bảo mật vault hệ điều hành.
- Rust/Cargo không có trong container, máy chủ static.rust-lang.org không phân giải DNS tại thời điểm kiểm tra. Không có Rust/Tauri build nào được tạo hoặc kiểm thử.
- Native CI đã thêm scheduler regression nhưng chưa chạy. Chưa có bộ cài, code signing/notarization, browser native messaging, adaptive retries, global cap, native UX/high DPI, test file >4GB và disk-full thực tế. Không tự động phát hành.

## Quyết định phạm vi

Chọn hoàn thiện scheduler trên Python/Tkinter để giữ chất lượng kiểm chứng được thay vì thay thế engine bằng Rust chưa thể build. Dùng timestamp có UTC offset bắt buộc để tránh đoán múi giờ/DST. Không tự lưu bí mật, không tự tải sau restart. Chi tiết cách dùng và nâng cấp trong README.
