# Reporting a security issue

**Please report privately.** Use [Report a vulnerability](https://github.com/vietvanai/vietfetch/security/advisories/new) in the repository's **Security** tab when available. If this option is unavailable, use the public contact listed on the [maintainer's profile](https://github.com/vietvanai) if provided. Otherwise open a public issue asking only for a private contact channel. Do not describe the vulnerability there.

Include the affected version or commit, OS, whether browser integration was enabled, likely impact and a minimal reproduction with dummy data. Redact account names, tokens, signed URLs, cookies, file paths and identifying screenshots. Never send your database, system vault contents, browser profile or handoff session file. Stop testing if it would affect another person or service.

## Scope and handling

Reports for the current `main` branch and latest preview are welcome. There is no long-term support or guaranteed response window. The maintainer can reproduce a report in an isolated library, prepare a fix and regression test, then coordinate disclosure with the reporter. For an issue with a third-party dependency, identify its version.

- The desktop stores file names, paths and download metadata locally. Save full links to the OS vault only when needed. Anyone with access to your OS account may be able to access its data.
- Leave automatic browser capture off unless you need it. Keep the extension and native host paired and review destinations before accepting.
- If a private link was exposed, revoke or replace it at the source. Removing a post alone may leave copies.

## Báo cáo riêng tư

Ưu tiên **Security → Report a vulnerability**. Nếu nút này chưa có, dùng kênh liên hệ công khai trên hồ sơ người bảo trì nếu có, hoặc tạo issue chỉ để xin kênh riêng. Đừng mô tả lỗi bảo mật công khai. Gửi phiên bản, hệ điều hành, ảnh hưởng và cách tái hiện bằng dữ liệu giả. Không gửi liên kết có mã truy cập, cookie, hồ sơ trình duyệt, tệp phiên hay thư viện tải xuống.
