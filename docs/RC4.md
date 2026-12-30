# VietFetch 0.9.0 RC4

## Kết nối lần đầu

1. Cài EXE và chọn trình duyệt cần đăng ký. Với MSI và bản di động, đăng ký từ cửa sổ chào mừng. Trên Mac, hãy chép cả thư mục VietFetch Preview ra khỏi DMG trước khi mở ứng dụng.
2. Mở VietFetch, chọn Trình duyệt. Chọn tùy chọn tự mở nếu muốn đánh thức ứng dụng khi tiện ích gửi link. Nhấn Kết nối cạnh trình duyệt cần dùng để lưu thiết lập và mở thư mục tiện ích.
3. Trong Chrome, Edge hoặc Brave, vào trang quản lý tiện ích, bật chế độ nhà phát triển và nạp thư mục chromium vừa mở. Nếu đã dùng RC3, tải lại tiện ích từ thư mục RC4. Firefox dùng about:debugging, This Firefox, Load Temporary Add-on, chọn firefox/manifest.json. Bản tạm này cần nạp lại khi khởi động lại Firefox.
4. Mở tiện ích, kiểm tra kết nối. Bật Tự động bắt lượt tải và cấp quyền để chuyển các tệp HTTP(S) đang tải. Nếu không xác nhận trong 90 giây, trình duyệt sẽ tải tiếp.

## Video và âm thanh

Tải lại trang YouTube sau khi cài. Bấm Tải về ở góc trái trình phát hoặc dán liên kết một video vào Thêm URL. Chọn Kiểm tra video để tìm độ phân giải có sẵn. Mức bạn chọn là giới hạn trên. Tự động chọn mức cao nhất được hỗ trợ. VietFetch có thể ghép luồng hình MP4 và tiếng M4A hoặc dùng MP4 có sẵn cả hình và tiếng.

Ở trang khác, mở tiện ích để tìm tệp, video hoặc âm thanh trực tiếp. Bật nút tải riêng cho trang nếu cần. Quyền chỉ được yêu cầu cho trang vừa chọn. Bấm lại để tắt. Không hỗ trợ nguồn blob, nội dung được bảo vệ, phát trực tiếp hoặc video cần đăng nhập. Chỉ tải nội dung bạn được phép lưu. VietFetch không nhập cookie trình duyệt.

## Xử lý sự cố

Chọn Trình duyệt → Chẩn đoán kết nối. Nếu di chuyển thư mục cài đặt, kiểm tra đường dẫn đăng ký cũ. Đóng bản VietFetch cũ trước khi chạy bản mới. Kiểm tra quyền trong tiện ích, làm mới tab và thử dán một liên kết tệp trực tiếp để phân biệt lỗi nguồn video với lỗi cầu nối. Nếu YouTube yêu cầu xác minh, dùng tùy chọn tải chính thức của dịch vụ.
