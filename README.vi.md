# VietFetch

[English](README.md) · [Trang dự án](https://vietvanai.github.io/vietfetch/) · [Hướng dẫn chi tiết](docs/guide/usage.vi.md) · [Các phiên bản](https://github.com/vietvanai/vietfetch/releases) · [Đóng góp](CONTRIBUTING.md)

VietFetch giúp bạn tải nhiều tệp qua HTTP(S), hẹn giờ và xem tiến độ từng phần của tệp. Ứng dụng lưu hàng đợi ngay trên máy, không yêu cầu tài khoản.

**[0.9.0 RC2](https://github.com/vietvanai/vietfetch/releases/tag/v0.9.0-rc.2) · Bản thử nghiệm từ mã nguồn.** Hãy dùng thư viện riêng khi thử. Các bộ cài Windows và macOS vẫn đang được kiểm tra. Giữ nguyên cơ chế bảo vệ của hệ điều hành.

![Cửa sổ VietFetch với hàng đợi, tốc độ, phân loại và thông tin tệp](docs/screenshots/vi-light.png)

## Chạy lần đầu

[Tải mã nguồn ZIP](https://github.com/vietvanai/vietfetch/releases/download/v0.9.0-rc.2/VietFetch-0.9.0-RC2-source.zip), kiểm tra mã SHA-256 rồi giải nén và mở thư mục có tệp `run_windows.cmd`. Bạn cần Python từ 3.10 có Tkinter, khuyến nghị 3.12. Chạy từng lệnh và đóng cửa sổ kiểm tra Tk trước khi chạy lệnh tiếp theo.

Trong thư mục chứa ZIP, dùng `Get-FileHash .\VietFetch-0.9.0-RC2-source.zip -Algorithm SHA256` trên PowerShell hoặc `shasum -a 256 VietFetch-0.9.0-RC2-source.zip` trên macOS. So sánh kết quả với dòng **source.zip** trong [SHA256SUMS.txt](https://github.com/vietvanai/vietfetch/releases/download/v0.9.0-rc.2/SHA256SUMS.txt). Nếu mã khác nhau, dừng lại trước khi giải nén.

**Windows · PowerShell**

```powershell
py -3.12 -m tkinter
py -3.12 -m vietfetch --lang vi --data-dir "$env:LOCALAPPDATA\VietFetch-RC2"
```

**macOS · Terminal**

```sh
python3 -m tkinter
python3 -m vietfetch --lang vi --data-dir "$HOME/VietFetch-RC2"
```

Lệnh trên tách dữ liệu thử khỏi thư viện FlowDown mặc định. Đổi ngôn ngữ và giao diện ở góc dưới bên trái. Bạn có thể dùng tính năng tải cơ bản ngay mà không cần cài thêm gói Python.

## Tải thử một tệp

1. Bấm **Thêm URL**. Dán liên kết trực tiếp, chẳng hạn [tệp giấy phép của VietFetch](https://raw.githubusercontent.com/vietvanai/vietfetch/main/LICENSE), rồi chọn một tên tệp chưa có trong thư mục đích.
2. Nếu nhà phát hành cung cấp mã SHA-256, nhập mã để kiểm tra tệp. Bấm **Thêm và tải**, rồi mở **Tiến trình** để theo dõi từng phần.
3. Với tệp lớn, thử **Tạm dừng** rồi **Tiếp tục**. Ứng dụng có thể phải tải lại nếu máy chủ không hỗ trợ tiếp tục hoặc nội dung đã thay đổi.

| Nhu cầu | Cách làm |
| --- | --- |
| Tải nhiều tệp | Mở **Tải hàng loạt**, nhập tối đa 100 liên kết khác nhau và xem trước tên tệp. |
| Tải ngoài giờ làm việc | Chọn **Hẹn giờ** cho một lần hoặc theo chu kỳ. Giữ ứng dụng mở đến khi hoàn tất. |
| Chia tệp theo thư mục | Mở **Quy tắc thư mục**, chọn tên miền hoặc đuôi tệp rồi kiểm tra nơi lưu. |
| Nhận liên kết từ trình duyệt | [Cài kết nối tùy chọn](docs/BROWSER_SETUP.md) cho Chrome, Edge, Brave hoặc Firefox. Xác nhận lượt tải trên ứng dụng. |

[Tiến độ từng phần](docs/screenshots/segments.png) · [Thống kê](docs/screenshots/statistics.png) · [Giao diện tối](docs/screenshots/en-dark.png)

Ảnh chụp từ ứng dụng chạy trên Linux với dữ liệu mẫu. Tốc độ trong ảnh chỉ dùng để minh họa.

## Bảo vệ dữ liệu

Trước khi nâng cấp, thoát hẳn ứng dụng và sao lưu thư viện cùng các thư mục tải dở. VietFetch chỉ lưu URL đầy đủ qua các phiên khi bạn chọn lưu vào kho bảo mật của hệ điều hành. Thư viện vẫn chứa tên tệp, đường dẫn và thông tin lượt tải. Đừng đưa thư viện hoặc liên kết riêng tư lên mục báo lỗi công khai.

[Hướng dẫn nâng cấp](docs/guide/usage.vi.md) · [Thay đổi](CHANGELOG.md) · [Báo lỗi](https://github.com/vietvanai/vietfetch/issues/new/choose) · [Bảo mật](SECURITY.md) · [Giấy phép MIT](LICENSE) · [Ghi nhận nguồn](NOTICE.md)
