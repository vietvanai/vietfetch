# FlowDown v0.2.0 — QA report

**Kết luận:** pre-alpha reference implementation đủ điều kiện thử nghiệm nội bộ có kiểm soát, không đủ điều kiện phát hành sản phẩm chính thức. Kết quả chạy thật trong Linux container, Python 3, Tkinter, Xvfb, HTTP fixture local. Không tải nội dung người dùng hay kết nối tài khoản bên ngoài.

| Nhóm | Số test | Kết quả |
|---|---:|---|
| HTTP engine / persistence / integrity | 23 | PASS |
| Batch expansion và conflict preview | 4 | PASS |
| UI desktop integration | 3 | PASS |
| Tổng | 30 | PASS |

Raw log: `qa/test_results.txt`. Bằng chứng UI: `qa/desktop_light.png`, `qa/desktop_dark.png`, `qa/desktop_vi.png`, `qa/add_url.png`.

## Kết quả đáng chú ý

- Fixture 4,016,000 byte tải bằng nhiều worker, so sánh trực tiếp toàn bộ byte với nguồn và SHA-256; server ghi nhận nhiều request đang chạy đồng thời.
- Pause/resume xác minh request mới bắt đầu tại offset khác đầu phân đoạn; khôi phục sau đóng app và buộc kill subprocess với checkpoint đã commit. File cuối khớp fixture.
- Đổi ETag, đổi URL không có trusted hash, sai range, vượt độ dài range, response bị cắt, checkpoint bị sửa, hash sai và trùng đích: không xuất file không hợp lệ, không ghi đè.
- Server 200 không hỗ trợ Range hoặc weak ETag: single stream. Unknown length và empty file được xử lý. 403 yêu cầu link; 429 báo lỗi kiểm soát, không retry dồn dập.
- Batch giới hạn 100, dedup, preview tên file thay thế; UI yêu cầu preview trước confirm và kiểm thử tải thật 2 file.
- UI kiểm thử tạo lượt tải bằng hộp thoại, lọc/tìm kiếm, theme, locale, thu nhỏ cửa sổ. Phát hiện và sửa việc hàng nút ở Add URL dialog bị cắt; kiểm thử vị trí nút nằm trong dialog.

## Không được suy diễn từ PASS

Chưa kiểm thử trên Windows/macOS hoặc ARM64, chưa đo tốc độ với mạng thực/CDN/TLS, chưa thử file >4GB, chưa kiểm thử disk full thật, điện mất đột ngột, symlink adversary/race toàn diện, nhiều user local, proxy, OS secret vault, scheduler/DST, browser extension, install/upgrade/uninstall, code signing, screen reader, high DPI và 10k tasks. Chưa có installer native, không có kết quả GitHub Actions. Hạn chế về hard link và yêu cầu nhập lại URL khi mở app mô tả trong README. Tauri/Rust implementation chưa bắt đầu do thiếu toolchain.

## Gate phát hành

Native matrix, security review và OS UX acceptance chưa đạt. Chỉ cho phép chạy source pre-alpha với URL được phép tải và dữ liệu không quan trọng. Không phát hành rộng rãi. Các báo cáo này phân biệt SHA-256 đã tính với SHA-256 khớp giá trị tin cậy từ nguồn.
