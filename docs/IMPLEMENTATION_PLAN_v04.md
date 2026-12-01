# VietFetch — kế hoạch và quality gates (v0.4)

| Gate | Trạng thái | Điều kiện còn lại |
|---|---|---|
| G0 Thiết kế & UX | Đã có prototype v0.1 | Native UX acceptance |
| G0b Brand identity | PASS trên Linux, 7/7 brand tests | Native icon acceptance và trademark clearance |
| G1 Engine tham chiếu | 23 regression PASS | File lớn, disk-full, TLS/CDN, filesystem matrix |
| G2 Desktop tham chiếu | 5 UI test PASS | OS thực, DPI, accessibility |
| G3 Smart Download | Batch, per-task limit, refresh, one-shot scheduler PASS | Global cap, retry/backoff, queue group/recurrence |
| G4 Rust/Tauri | BLOCKED toolchain | Cargo + dependencies, port, parity tests, build desktop |
| G5 Browser integration | PENDING | Native messaging, consent, URL handling, OS registration |
| G6 Release | PENDING | Native CI, signed installers, security review, smoke tests |

## Vòng triển khai tiếp theo

1. Khi có Rust toolchain và mạng package registry: khóa dependency versions, port theo các contract của engine Python (HTTP probe, strong ETag, segment checkpoint, no-clobber, scheduler), chạy fixtures hiện có trên cả hai backend trước khi đổi UI sang Tauri/React. Không xóa reference Python trước parity.
2. Hoàn thiện giới hạn băng thông tổng và HTTP 429/503 Retry-After, backoff có giới hạn, cancellation, kiểm thử nhiều host/worker và không retry lỗi integrity/permission. Thiết kế quyền cho OS credential vault, lịch nhóm và khôi phục.
3. Browser extension dùng native messaging, chỉ nhận URL do người dùng chọn, xác thực client, không lắng nghe cổng mạng công khai, không lấy cookie ngoài phạm vi đồng ý. QA bằng fixture và link được phép.
4. Chạy native CI trên Windows/macOS với đủ architecture đích; kiểm thử UI native, sleep/wake, mất mạng, tài nguyên lớn, quyền ghi, filesystem, migration. Ký code và notarize theo nền tảng, kiểm thử install/update/uninstall. Chỉ release khi các gate đạt và có log/artifact thực tế.

Không đánh dấu PASS cho công việc chưa có bằng chứng. Chi tiết lịch tải và quyết định thiết kế xem QA_REPORT.md, README.md. Lịch sử v0.2 xem IMPLEMENTATION_PLAN_v02.md.
