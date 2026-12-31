# VietFetch 0.9.0 RC9

## Khôi phục lượt tải YouTube

Khi một lượt tải YouTube báo lỗi, bấm đúp vào tệp để mở cửa sổ tiến độ. VietFetch hiển thị nguyên nhân, giới hạn chất lượng và cách xử lý. Đường dẫn gốc chỉ có trong bộ nhớ của phiên làm việc. Sau khi khởi động lại, bạn có thể cần cung cấp lại liên kết.

- **Mở YouTube** mở đúng trang xem video, bỏ tham số chia sẻ và theo dõi. Nếu dịch vụ yêu cầu đăng nhập hoặc xác minh, dùng chức năng tải chính thức khi có. VietFetch không nhập cookie hay sử dụng phiên đăng nhập của trình duyệt.
- **Chép chẩn đoán** chép phiên bản, hệ điều hành, mã lỗi, mức chất lượng và số byte vào bảng tạm. Tên tệp, thư mục lưu, liên kết và mã video không có trong nội dung này.
- **Kiểm tra lại** đọc danh sách định dạng công khai. Dùng **So sánh** để đổi chất lượng rồi bấm **Tải lại** khi sẵn sàng. Lượt tải video bắt đầu lại từ đầu, giữ tên, nơi lưu, hàng đợi và giới hạn tốc độ. Nếu tệp đã xuất hiện ở đích hoặc tác vụ đã thay đổi, ứng dụng từ chối dùng kết quả cũ.
- **Dừng chờ** có trong cả ứng dụng và menu tiện ích trên YouTube. Phản hồi muộn bị bỏ qua. Nếu nguồn đã yêu cầu xác minh, lỗi mạng khi kiểm tra lại sẽ giữ nguyên cảnh báo. VietFetch chỉ mở lại nút tải cho video này khi tiện ích tìm thấy định dạng công khai phù hợp.

Bản thử nghiệm chưa ký phát hành. Đóng VietFetch trước khi nâng cấp và sao lưu dữ liệu cần giữ. Sau khi nâng cấp từ RC8, nạp lại tiện ích từ thư mục RC9 và làm mới trang video.

## Chọn chất lượng theo dung lượng

Trong tiện ích trên YouTube, bấm mũi tên cạnh **Tải về** rồi chọn **Kiểm tra chất lượng và dung lượng**. Sau khi có kết quả, có thể chọn mức 25, 50 hoặc 100 MiB để VietFetch gợi ý độ phân giải cao nhất có ước tính phù hợp. Mức không có dung lượng ước tính sẽ không được chọn theo cách này. Bạn vẫn có thể chọn thủ công.

Trong cửa sổ xác nhận trên máy tính, bấm **Kiểm tra video** rồi **So sánh**. Đặt dung lượng mong muốn, chọn một dòng phù hợp rồi bấm **Chọn mức này**. Chỉ khi bấm **Tải ngay** ứng dụng mới bắt đầu tải. Tùy chọn **Tải sau** lưu tác vụ để bạn chủ động bắt đầu. Mức dung lượng dùng để gợi ý tại thời điểm kiểm tra. Khi bắt đầu, ứng dụng chỉ lưu giới hạn độ phân giải. Dung lượng thực tế có thể khác nếu nguồn thay đổi hoặc cần ghép luồng.

Khi đang kiểm tra, bấm **Dừng chờ** để bỏ qua kết quả sắp trả về. Lệnh này không tự tạo lượt tải và yêu cầu mạng có thể vẫn chạy đến khi hết thời gian chờ. Lỗi kết nối tạm thời khi tải được xử lý theo số lần thử lại đã đặt. VietFetch dừng khi nguồn yêu cầu đăng nhập, xác minh hoặc từ chối. Hãy dùng chức năng chính thức của YouTube nếu có. Ứng dụng không nhận cookie hay thông tin đăng nhập.

## Kết nối lần đầu

1. Cài EXE và chọn trình duyệt cần đăng ký. Với MSI và bản di động, đăng ký từ cửa sổ chào mừng. Trên Mac, hãy chép cả thư mục VietFetch Preview ra khỏi DMG trước khi mở ứng dụng.
2. Mở VietFetch, chọn Trình duyệt. Chọn tùy chọn tự mở nếu muốn đánh thức ứng dụng khi tiện ích gửi link. Nhấn Kết nối cạnh trình duyệt cần dùng để lưu thiết lập và xem hướng dẫn cài đặt.
3. Trong Chrome, Edge hoặc Brave, vào trang quản lý tiện ích, bật chế độ nhà phát triển và dùng đường dẫn ở bước 2 để nạp thư mục chromium. Nếu đã dùng RC8 hoặc bản cũ hơn, tải lại tiện ích từ thư mục RC9. Firefox dùng about:debugging, This Firefox, Load Temporary Add-on, chọn firefox/manifest.json. Bản tạm này cần nạp lại khi khởi động lại Firefox.
4. Mở tiện ích, kiểm tra kết nối. Bật Tự động bắt lượt tải và cấp quyền để chuyển các tệp HTTP(S) đang tải. Nếu không xác nhận trong 90 giây, trình duyệt sẽ tải tiếp.

## Nút tải trên YouTube

Nếu chưa thấy nút Tải về, kiểm tra tiện ích đã bật và có quyền chạy trên YouTube. Tải lại trang sau khi cài hoặc cập nhật tiện ích. Trên trang xem video, nút có thể xuất hiện ở góc trái màn hình trong lúc trình phát đang tải. Nút tạm ẩn khi có quảng cáo.

1. Nhấn mũi tên cạnh Tải về, chọn **Kiểm tra chất lượng và dung lượng**. VietFetch chỉ kiểm tra khi bạn yêu cầu. Ứng dụng có thể tự mở nếu bạn đã bật tùy chọn đó.
2. Chọn một mức có sẵn hoặc Tự động. Dấu gạch ngang chỉ mức không có sẵn. Dung lượng là ước tính. Với video dọc, VietFetch tính chất lượng theo cạnh ngắn, ví dụ 720 × 1280 là 720p. Khi chuyển sang video khác, kết quả kiểm tra cũ sẽ bị bỏ qua.
3. Nhấn **Tải về**, kiểm tra tên và nơi lưu, rồi xác nhận trong VietFetch. Chỉ thao tác xác nhận mới tạo lượt tải. Có thể chọn giới hạn tối đa và gửi liên kết thẳng sang ứng dụng mà không kiểm tra trước.

Kết quả trong tiện ích chỉ gồm độ phân giải và dung lượng hoặc lý do chưa thể kiểm tra. VietFetch không đọc cookie hay gửi đường dẫn luồng video cho trang. Chất lượng có thể thay đổi giữa lúc kiểm tra và tải. Tốc độ và tiến độ dựa trên dữ liệu tải qua mạng. Tệp sau khi ghép có thể khác dung lượng ban đầu.

## Video và âm thanh

Tải lại trang YouTube sau khi cài. Dùng mũi tên cạnh nút Tải về để chọn Tự động hoặc mức tối đa từ 144p tới 2160p. Tiện ích nhớ lựa chọn cho lần mở sau. Danh sách này chỉ đặt giới hạn, không đảm bảo nguồn có sẵn mức đã chọn. Bấm Tải về ở góc trái trình phát hoặc dán liên kết một video vào Thêm URL. Chọn Kiểm tra video để tìm độ phân giải có sẵn. Mức bạn chọn là giới hạn trên. Tự động chọn mức cao nhất được hỗ trợ. VietFetch có thể ghép luồng hình MP4 và tiếng M4A hoặc dùng MP4 có sẵn cả hình và tiếng. Khi cần, VietFetch ghép luồng hình VP9 từ WebM với âm thanh và tạo MP4. Trình phát cần hỗ trợ VP9.

Ở trang khác, mở tiện ích để tìm tệp, video hoặc âm thanh trực tiếp. Bật nút tải riêng cho trang nếu cần. Quyền chỉ được yêu cầu cho trang vừa chọn. Bấm lại để tắt. Không hỗ trợ nguồn blob, nội dung được bảo vệ, phát trực tiếp hoặc video cần đăng nhập. Chỉ tải nội dung bạn được phép lưu. VietFetch không nhập cookie trình duyệt.

## Xử lý sự cố

Chọn Trình duyệt → Chẩn đoán kết nối. Nếu di chuyển thư mục cài đặt, kiểm tra đường dẫn đăng ký cũ. Đóng bản VietFetch cũ trước khi chạy bản mới. Kiểm tra quyền trong tiện ích, làm mới tab và thử dán một liên kết tệp trực tiếp để phân biệt lỗi nguồn video với lỗi cầu nối. Nếu YouTube yêu cầu xác minh, dùng tùy chọn tải chính thức của dịch vụ.

## Kiểm tra video trước khi tải

Nhấn Kiểm tra video để VietFetch đọc thông tin công khai, ước tính dung lượng và gợi ý tên tệp. Tên bạn đã nhập sẽ được giữ lại. Tên và dung lượng là thông tin tại thời điểm kiểm tra. Nguồn có thể thay đổi khi bắt đầu tải. VietFetch không vượt giới hạn độ phân giải bạn chọn.

Khi ứng dụng chưa kết nối, bấm Thử lại sau khi hoàn tất đăng ký hoặc Sao chép link để dán vào Thêm URL. VietFetch chỉ sao chép địa chỉ video khi bạn nhấn nút. Các liên kết chia sẻ, Shorts và liên kết xem cùng một video được coi là trùng nhau khi tạo tác vụ mới.

Với nguồn công khai tương thích, RC9 có thể dùng MP4 có sẵn tiếng, ghép thêm M4A, chuyển âm thanh Opus sang AAC hoặc đóng gói lại HLS có sẵn cả hình và tiếng. VietFetch thử đọc cả hai luồng trước khi hoàn tất tệp. Nếu YouTube yêu cầu đăng nhập, xác minh hoặc giới hạn quyền xem, chọn Mở YouTube và dùng phương thức tải chính thức nếu có. Đăng nhập trong trình duyệt không cấp phiên đăng nhập đó cho VietFetch.
