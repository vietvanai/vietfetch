# FlowDown — kế hoạch triển khai theo quality gate

Tên tạm: FlowDown. Sản phẩm mục tiêu: Windows 10/11 và macOS (Intel/Apple Silicon; bản ARM64 Windows đánh giá riêng), một codebase chính thức Tauri/Rust/React. Mục tiêu không đồng nghĩa đã hỗ trợ từng nền tảng.

| Gate | Trạng thái hiện tại | Tiêu chí để qua gate tiếp theo |
|---|---|---|
| G0 – Product design | Đã có v0.1 | Chốt phạm vi và các hành vi an toàn, giữ prototype làm tham chiếu |
| G1 – HTTP engine | PASS trên Linux fixture (reference Python) | Chuyển logic sang Rust, chạy bộ fixture tương đương; đo CPU/RAM, TLS, CDN và file >4GB |
| G2 – Persistence / recovery | PASS các test hiện tại (reference) | SQLite migration, OS secret vault, khôi phục khi kill/power loss, disk full, file bị đổi, startup reconciliation, Windows/macOS filesystems |
| G3 – Desktop UI | PASS 3 smoke test Linux/Xvfb; chưa nghiệm thu nền tảng đích | Port giao diện React/Tauri; UX/UI đồng nhất, native dialogs, bàn phím, a11y, DPI 100–200%, giao diện ngôn ngữ đầy đủ, system tray |
| G4 – Smart download | PARTIAL: batch preview, tốc độ mỗi job, refresh link có điều kiện | Queue group, global/per-host rate limiter, Retry-After + backoff, lịch theo timezone/DST, proxy hợp lệ, export/import manifest đã lọc bí mật |
| G5 – Browser integration | NOT STARTED | Native messaging host, extension IDs/allowlist, xác nhận tải và quyền theo origin; thử Chrome/Edge/Firefox/Brave. Safari đánh giá riêng |
| G6 – Full QA | PARTIAL: 30 test reference | Port tests, matrix OS/architecture, dữ liệu dài hạn, install/upgrade/uninstall, malicious responses, performance, accessibility, hồi phục dữ liệu |
| G7 – Release | BLOCKED: cần runtime native, signing identity | Build native, code signing Windows, notarization macOS, checksum, release notes, update signatures và rollback. Không phát hành nếu gate G6 fail |

## Thứ tự thực hiện tiếp theo

1. Chốt source reference và bộ fixture thành bộ regression test; giữ hành vi bảo toàn partial và chống ghi đè.
2. Tạo dự án Rust: `engine`, `transport`, `storage`, `queue`, `integrity`, `platform`. Dùng adapter HTTP và OS storage; triển khai từng hàm thay vì sao chép giao diện mô phỏng. Chỉ chuyển UI sang engine Rust sau khi bộ regression test đạt.
3. Tạo Tauri/React shell, API commands hạn chế quyền; event progress tối đa 4–10Hz. Dùng thiết kế v0.1 làm chuẩn, các chức năng chưa có được ẩn hoặc ghi rõ pending.
4. Hoàn thành queue/scheduler và browser extension có giới hạn quyền. Media và torrent tách scope, chỉ hỗ trợ tài nguyên có quyền truy cập/lưu.
5. Build CI native riêng, smoke test sau đóng gói, review lỗi và trải nghiệm trên thiết bị thật; ký bộ cài và phát hành sau nghiệm thu.

## Quality gates không được bỏ qua

- Không ghép dữ liệu nếu nguồn/validator không khớp. Không ghi đè file đích. Không xuất URL chứa token hoặc credential.
- Mọi chức năng cần ít nhất test happy path, negative path và lỗi phục hồi; thay đổi engine chạy lại toàn bộ regression suite.
- Mọi tính năng có quyền hệ thống hoặc browser phải opt-in và tối thiểu quyền, có hướng dẫn thu hồi.
- Không dùng từ PASS cho nền tảng chưa kiểm thử. CI configuration không phải CI result. UI prototype không phải native installer.
