# Đối chiếu chức năng VietFetch và IDM

Đối chiếu theo [danh sách tính năng IDM](https://www.internetdownloadmanager.com/features2.html) và [cài đặt IDM](https://www.internetdownloadmanager.com/support/using_idm/options.html). Mỗi bước phát triển được kiểm thử trước khi nâng mức hỗ trợ.

| Nhóm chức năng | VietFetch hiện tại | Phần cần bổ sung |
|---|---|---|
| Tích hợp trình duyệt | Gửi link từ menu chuột phải và popup. Nhánh này thêm phát hiện lượt tải mới trên Chromium sau khi cấp quyền. | Tiếp quản một lượt tải duy nhất, ngoại lệ theo trang và loại tệp, tích hợp Firefox tương ứng, phát hành tiện ích chính thức. |
| Video và âm thanh | Tải trực tiếp và chuyển nguồn media từ trình duyệt. Hộp thoại video thử nghiệm dùng yt-dlp/FFmpeg để tải MP4, HLS/DASH, chọn độ phân giải tối đa và ghép audio. | Xác minh YouTube thực tế, xây dựng bảng tải media xuất hiện trên trang, kết nối video với hàng đợi và mở rộng bộ định dạng. |
| Động cơ tải và khôi phục | Tải phân đoạn, thử lại, giới hạn băng thông, xác minh dữ liệu, tiếp tục theo checkpoint. | Điều chỉnh phân đoạn theo kết nối đang chạy, bổ sung giao thức phù hợp và kiểm thử lỗi diện rộng. |
| Hàng đợi và lịch | Nhóm, ưu tiên, giới hạn số lượt đồng thời, lịch chạy một lần. | Lịch lặp, lịch và chính sách riêng cho từng hàng đợi, thao tác sau khi hàng đợi hoàn tất. |
| Quản lý tệp | Giao diện VI/EN, tìm kiếm, phân loại theo loại tệp, nhập danh sách URL. | Thư mục lưu theo quy tắc, nhập/xuất danh sách, phát hiện clipboard theo tùy chọn. |
| Thu thập tệp từ website | Nhập danh sách URL thủ công. | Site Grabber có giới hạn độ sâu và phạm vi, bộ lọc tệp và xem trước hàng đợi. |
| Kết nối và tài khoản | Credential Vault theo hệ điều hành lưu URL đã chọn. | Proxy/SOCKS, xác thực theo miền, cài đặt kết nối và quy tắc lưu thông tin đăng nhập. |
| Trải nghiệm và bảo trì | Giao diện sáng/tối, System Tray, báo khi có bản mới, các gói thử nghiệm cho Windows/macOS. | Thông báo và thao tác hệ thống có thể tùy chỉnh, bộ cài đã ký, cập nhật tự động đã xác minh và kiểm thử trên máy người dùng. |
