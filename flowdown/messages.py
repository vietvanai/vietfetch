"""Translate at display time so stored diagnostics remain language independent."""
import re

VI = {
 'The selection changed. Preview the links again.': 'Lượt tải hoặc tệp đích đã thay đổi. Hãy xem trước lại.',
 'Paste up to 100 links, one per line.': 'Dán tối đa 100 liên kết, mỗi dòng một liên kết.',
 'Paste at least one link.': 'Hãy dán ít nhất một liên kết.',
 'This link does not match the original video. Add a new task for a different file.': 'Liên kết không khớp video gốc. Hãy tạo lượt tải mới nếu muốn lưu tệp khác.',
 'The saved source is out of date. Save the current link again.': 'Liên kết đã lưu không còn khớp. Hãy lưu lại liên kết hiện tại.',
 'A batch is limited to 100 unique URLs.': 'Mỗi đợt tối đa 100 URL khác nhau.',
 'An explicit time-zone offset is required.': 'Cần ghi rõ độ lệch múi giờ.',
 'Another VietFetch/FlowDown instance is using this library.': 'Một phiên VietFetch khác đang dùng thư viện này.',
 'Choose a safe, cross-platform filename (maximum 160 characters).': 'Chọn tên tệp hợp lệ trên cả Windows và macOS, tối đa 160 ký tự.',
 'Choose an existing destination folder and file name.': 'Chọn thư mục có sẵn và nhập tên tệp.',
 'Choose an existing destination folder.': 'Chọn thư mục đích đã tồn tại.',
 'Choose low, normal, or high priority.': 'Chọn mức ưu tiên thấp, bình thường hoặc cao.',
 'Connections must be between 1 and 16.': 'Nhập số kết nối từ 1 đến 16.',
 'Could not read the operating system vault.': 'Không thể đọc kho bảo mật của hệ điều hành.',
 'Could not remove the saved source from the operating system vault.': 'Không thể xóa URL khỏi kho bảo mật.',
 'Could not save appearance settings.': 'Không thể lưu giao diện.',
 'Could not save the update preference.': 'Không thể lưu tùy chọn cập nhật.',
 'Could not save to the operating system vault.': 'Không thể lưu vào kho bảo mật.',
 'Destination already exists; choose another filename.': 'Tệp đã tồn tại. Hãy chọn tên khác.',
 'Destination appeared during transfer; original file untouched.': 'Đã có tệp cùng tên xuất hiện trong lúc tải. Tệp đó vẫn nguyên vẹn.',
 'Destination exists; no overwrite performed.': 'Tệp đã tồn tại. VietFetch không ghi đè.',
 'Destination reserved by another download.': 'Một lượt tải khác đã chọn đường dẫn này.',
 'Download not found.': 'Không tìm thấy lượt tải.',
 'Enter at least one URL.': 'Nhập ít nhất một URL.',
 'File identity changed during probe.': 'Tệp nguồn đã thay đổi trong lúc kiểm tra.',
 'File size changed during probe.': 'Dung lượng tệp đã thay đổi trong lúc kiểm tra.',
 'Filesystem cannot safely publish via hard link; partials retained.': 'Hệ thống tệp không hỗ trợ tạo liên kết cứng an toàn. Đã giữ dữ liệu tải dở.',
 'Final file length mismatch.': 'Dung lượng tệp sau khi ghép không khớp.',
 'Final verification is in progress.': 'Đang xác minh tệp lần cuối.',
 'Global limit must be a non-negative integer (bytes/s).': 'Giới hạn tổng phải là số nguyên không âm, tính bằng byte/giây.',
 'HTTP 416: range unavailable.': 'HTTP 416: Máy chủ không cung cấp đoạn dữ liệu yêu cầu.',
 'HTTPS downgrade blocked.': 'Đã chặn chuyển hướng từ HTTPS sang HTTP.',
 'Incomplete file response.': 'Máy chủ chưa gửi đủ dữ liệu tệp.',
 'Incomplete probe response.': 'Phản hồi kiểm tra chưa đầy đủ.',
 'Incomplete range response.': 'Máy chủ chưa gửi đủ dữ liệu của đoạn tải.',
 'Insufficient disk space for download and verified final file; partials retained.': 'Không đủ chỗ cho dữ liệu tải và tệp đã xác minh. Đã giữ dữ liệu tải dở.',
 'Invalid Content-Length.': 'Giá trị Content-Length không hợp lệ.',
 'Invalid HTTP request.': 'Yêu cầu HTTP không hợp lệ.',
 'Invalid URL.': 'URL không hợp lệ.',
 'Invalid byte range.': 'Phạm vi byte không hợp lệ.',
 'Invalid language': 'Ngôn ngữ không hợp lệ.',
 'Invalid probe response.': 'Phản hồi kiểm tra không hợp lệ.',
 'Invalid theme': 'Giao diện không hợp lệ.',
 'Invalid time-zone offset.': 'Độ lệch múi giờ không hợp lệ.',
 'Local checkpoint is damaged; partials retained for inspection.': 'Dữ liệu đánh dấu tiến độ bị hỏng. Đã giữ phần tải dở để kiểm tra.',
 'Missing or invalid Content-Range.': 'Thiếu Content-Range hoặc giá trị không hợp lệ.',
 'Network connection failed.': 'Không thể kết nối mạng.',
 'Network interrupted during transfer.': 'Kết nối mạng bị gián đoạn khi tải.',
 'No idle schedule to cancel.': 'Không có lịch chờ để hủy.',
 'No saved source is available for this download.': 'Chưa lưu URL cho lượt tải này.',
 'Numbered range must contain 1-100 URLs.': 'Dải số phải tạo ra từ 1 đến 100 URL.',
 'Only one numbered range per URL is supported.': 'Mỗi URL chỉ hỗ trợ một dải số.',
 'Other segment failed.': 'Một đoạn tải khác gặp lỗi.',
 'Oversized range response.': 'Máy chủ gửi nhiều dữ liệu hơn phạm vi yêu cầu.',
 'Pause an unfinished task before scheduling it.': 'Tạm dừng lượt tải trước khi hẹn giờ.',
 'Pause the task before removing it.': 'Tạm dừng lượt tải trước khi xóa.',
 'Queue name must be 40 characters or fewer, without control characters.': 'Tên nhóm tối đa 40 ký tự và không được chứa ký tự điều khiển.',
 'Range length mismatch.': 'Độ dài đoạn tải không khớp.',
 'Re-enter the source URL before scheduling.': 'Nhập lại URL nguồn trước khi hẹn giờ.',
 'Re-enter the source before saving it.': 'Nhập lại URL nguồn trước khi lưu.',
 'Remote identity changed or cannot be verified. Original partials preserved; use original link or create a new task.': 'Tệp nguồn đã thay đổi hoặc không thể xác minh. Đã giữ '
                                                                                                                        'phần tải dở. Hãy dùng URL ban đầu hoặc tạo lượt tải mới.',
 'Retry count must be between 0 and 5.': 'Nhập số lần thử lại từ 0 đến 5.',
 'SHA-256 mismatch. File not published.': 'Mã SHA-256 không khớp. Chưa lưu tệp vào vị trí đích.',
 'SHA-256 must contain 64 hexadecimal characters.': 'Mã SHA-256 phải gồm 64 ký tự thập lục phân.',
 'Select an exact group and a valid action.': 'Chọn một nhóm cụ thể và thao tác hợp lệ.',
 'Server returned a different or invalid range; partials retained.': 'Máy chủ trả về sai đoạn dữ liệu. Đã giữ phần tải dở.',
 'Speed limit must be between 0 and 1 TiB/s.': 'Giới hạn tốc độ phải từ 0 đến 1 TiB/s.',
 'Start must be in the future.': 'Thời điểm bắt đầu phải ở tương lai.',
 'Stop must be later than start.': 'Thời điểm dừng phải sau thời điểm bắt đầu.',
 'TLS connection failed; check certificate and link.': 'Không thể kết nối TLS. Kiểm tra chứng chỉ và URL.',
 'TLS connection interrupted.': 'Kết nối TLS bị gián đoạn.',
 'TLS validation failed; check certificate and link.': 'Không thể xác minh TLS. Kiểm tra chứng chỉ và URL.',
 'Task cannot be resumed now.': 'Chưa thể tiếp tục lượt tải này.',
 'The protected source vault is unavailable on this platform.': 'Hệ điều hành này chưa hỗ trợ kho bảo mật.',
 'The saved source is missing. Re-enter the download URL.': 'Không tìm thấy nguồn đã lưu. Hãy nhập lại URL.',
 'Unexpected content encoding; download stopped safely.': 'Kiểu mã hóa nội dung không phù hợp. Đã dừng tải an toàn.',
 'Unexpected partial directory; remove manually.': 'Thư mục tải dở không đúng định dạng. Hãy kiểm tra thủ công.',
 'Unexpected response to probe.': 'Phản hồi kiểm tra khác dự kiến.',
 'Unexpected single-stream response.': 'Phản hồi tải một luồng khác dự kiến.',
 'Unsafe checkpoint path.': 'Đường dẫn lưu tiến độ không an toàn.',
 'Unsafe partial directory.': 'Thư mục tải dở không an toàn.',
 'Unsafe partial file.': 'Tệp tải dở không an toàn.',
 'Unsafe staging path.': 'Đường dẫn tệp tạm không an toàn.',
 'Use YYYY-MM-DD HH:MM+07:00 or ISO 8601 with an explicit UTC offset.': 'Nhập thời gian theo mẫu 2027-01-31 14:30+07:00 hoặc ISO 8601 có múi giờ.',
 'Use a valid HTTP(S) URL without embedded credentials.': 'Nhập URL HTTP hoặc HTTPS hợp lệ, không kèm thông tin đăng nhập.',
 'VietFetch is closing.': 'VietFetch đang đóng.'}

VI.update({
    'Could not combine video and audio.': 'Không thể ghép hình và tiếng. Kiểm tra dung lượng trống và thành phần FFmpeg.',
    'The download changed. Check the video again.': 'Lượt tải đã thay đổi. Hãy đóng cửa sổ và kiểm tra lại video.',
    'Invalid video height.': 'Độ phân giải không hợp lệ.',
    'This video was removed or is no longer available.': 'Video đã bị gỡ hoặc không còn khả dụng. Kiểm tra lại liên kết.',
    'This video is private or restricted.': 'Video riêng tư hoặc giới hạn người xem. Hãy mở trên YouTube để kiểm tra.',
    'Live or upcoming videos cannot be saved.': 'Video đang phát trực tiếp hoặc chưa công chiếu. Hãy thử lại sau khi có bản ghi.',
    'Protected video cannot be saved.': 'Video được bảo vệ. VietFetch không hỗ trợ tải nội dung này.',
    'No compatible video within this resolution limit.': 'Không có video ở giới hạn này. Hãy chọn mức cao hơn.',
    'The video server declined this download.': 'Máy chủ từ chối tải. Hãy kiểm tra lại video sau.',
    'Video or audio is missing or unreadable.': 'Tệp thiếu hình hoặc tiếng, hoặc không đọc được. VietFetch chưa lưu tệp.',
    'YouTube requests sign-in. Use its official download option. VietFetch does not read browser cookies.': 'YouTube yêu cầu đăng nhập hoặc xác minh. Hãy dùng nút tải chính thức trên YouTube.',
    'Public MP4 with audio unavailable. Check the video or use the official download option.': 'Không lấy được MP4 công khai có âm thanh. Kiểm tra video hoặc dùng tùy chọn tải chính thức.',
    'Video support missing. Reinstall the full VietFetch package.': 'Thiếu thành phần video. Cài lại bộ VietFetch đầy đủ.',
    'Enter a single YouTube video link.': 'Nhập liên kết của một video YouTube.',
    'Select an MP4 destination for YouTube.': 'Chọn tên tệp có đuôi .mp4 cho video YouTube.',
    'Choose daily or weekly recurrence.': 'Chọn lặp hằng ngày hoặc hằng tuần.',
    'The stop time must not overlap the next occurrence.': 'Giờ dừng không được sau giờ bắt đầu kỳ kế tiếp.',
    'Could not create the next scheduled download.': 'Đã tải xong nhưng không tạo được lịch tiếp theo.',
    'Choose an interval from 0 to 1440 minutes.': 'Chọn khoảng cách từ 0 đến 1.440 phút.',
    'Re-enter the source URL to resume safely.': 'Nhập lại URL nguồn để tiếp tục tải an toàn.',
    'Automatic retry disabled or retry budget reduced.': 'Đã tắt hoặc giảm số lần thử lại tự động.',
    'Scheduled window ended before transfer started.': 'Đã hết giờ trước khi lượt tải bắt đầu.',
    'Re-enter URL and confirm a new schedule.': 'Nhập lại URL và xác nhận lịch mới.',
    'Enter the source URL.': 'Nhập URL nguồn.',
    'Re-enter the source URL.': 'Nhập lại URL nguồn.',
    'Retry cancelled or outside scheduled window.': 'Đã hủy thử lại hoặc đã hết giờ tải.',
    'I/O failure or interrupted transfer; partial data retained.': 'Lỗi đọc ghi hoặc tải bị gián đoạn. Đã giữ phần tải dở.',
    'Unexpected engine error; partial data retained.': 'Gặp lỗi khi tải. Đã giữ phần tải dở.',
    'Insufficient disk space or storage quota; partial data retained.': 'Không đủ dung lượng lưu trữ. Đã giữ phần tải dở.',
    'Destination or storage is not writable; partial data retained.': 'Không thể ghi vào nơi lưu. Đã giữ phần tải dở.',
    'Destination is required.': 'Hãy chọn nơi lưu tệp.',
    'renewed access or link required.': 'Cần cấp lại quyền truy cập hoặc nhập URL mới.',
    'temporary server error.': 'Máy chủ tạm thời gặp lỗi.',
    'request failed.': 'Yêu cầu thất bại.',
})


def diagnostic(error, lang):
    if not error:
        return '—'
    message = str(error)
    if lang != 'vi':
        return message
    suffix = ' Retry budget exhausted or server requested a long delay.'
    message, exhausted, _ = message.partition(suffix)
    result = VI.get(message)
    if not result:
        http = re.fullmatch(r'(HTTP [0-9]{3}: )(.+)', message)
        if http:
            result = http[1] + VI.get(http[2], 'Không thể tải từ máy chủ.')
        elif message.startswith('invalid literal for int'):
            result = 'Hãy nhập số nguyên cho các trường số.'
        elif message.startswith('Invalid isoformat') or isinstance(error, OverflowError):
            result = 'Ngày giờ không hợp lệ. Kiểm tra ngày, giờ và múi giờ.'
        elif isinstance(error, OSError):
            result = 'Không thể truy cập tệp hoặc thư mục. Kiểm tra đường dẫn và quyền truy cập.'
        else:
            result = 'Không thể thực hiện thao tác. Hãy kiểm tra dữ liệu và thử lại.'
    return result + (' Đã hết lượt thử hoặc máy chủ yêu cầu chờ quá lâu.' if exhausted else '')
