"""VietFetch desktop preview with a real HTTP engine (Tkinter)."""
from __future__ import annotations
import argparse
from collections import Counter
import os
import platform
import subprocess
import sys
import webbrowser
import threading
from queue import Empty, SimpleQueue
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from . import __version__
from .messages import diagnostic
from .power import FinishPlan, request_shutdown
from . import login, layout
from .statistics_view import History, open_statistics
from .toolbar import build_toolbar
from .transfer_view import TransferWindow
from . import video_recovery
from .dashboard import Graph, RowBars, choose_columns, sample_active
from .integration import browser_rows
from .tray import Tray
from .updates import check_release
from .engine import Engine, DownloadError, suggested_name, validate_url, ACTIVE
from .batch import available_path, category_dir, preview_batch
from .rule_editor import open_rules
from .schedule import parse_time, format_time, suggested_start
from datetime import datetime

PALETTES={
 'light':dict(bg='#F7F9FA',side='#EDF3F3',panel='#FFFFFF',text='#17292C',muted='#52676A',line='#DCE5E6',primary='#087B72',on='#FFFFFF',selected='#D1EFEB',danger='#A13232'),
 'dark':dict(bg='#111A1C',side='#172326',panel='#1B292C',text='#E6EFEF',muted='#A8BCBD',line='#334548',primary='#66D5C4',on='#102523',selected='#284A49',danger='#FFB6B6')}
WORDS={
 'vi':{'library':'THƯ VIỆN','all':'Tất cả','active':'Đang hoạt động','queued':'Đang chờ','paused':'Tạm dừng','completed':'Hoàn tất','attention':'Cần xử lý','downloads':'Lượt tải','new':'Thêm URL','batch':'Tải hàng loạt','search':'Tìm tên tệp','file':'Tên tệp','status':'Trạng thái','progress':'Tiến độ','size':'Dung lượng','speed':'Tốc độ','eta':'Còn lại','details':'CHI TIẾT','none':'Chọn một lượt tải để xem chi tiết.','pause':'Tạm dừng','resume':'Tiếp tục / Thử lại','refresh':'Nhập lại URL','folder':'Mở thư mục','remove':'Xóa bản ghi','theme':'Đổi giao diện','language':'English','ready':'Sẵn sàng tải tệp thật qua HTTP(S).','destination':'Nơi lưu','checksum':'SHA-256 kỳ vọng (tùy chọn)','connections':'Số kết nối (1–16)','limit':'Giới hạn KiB/s (0 = không giới hạn)','start':'Thêm và tải','queue':'Chỉ thêm','cancel':'Hủy','browse':'Chọn…','url':'URL nguồn','preview':'Xem trước','confirm':'Xác nhận tải','batch_hint':'Mỗi dòng một URL; hỗ trợ mẫu file[01-10].zip (tối đa 100 URL).','verify':'Xác minh','probe':'Đang kiểm tra','downloading':'Đang tải','pausing':'Đang tạm dừng','verifying':'Đang xác minh','needs_link':'Cần nhập URL','error':'Lỗi','mode':'Chế độ tải','source':'Nguồn','reason':'Thông tin','hash':'SHA-256 đã tính','no_hash':'Chưa có','empty':'Chưa có lượt tải. Nhấn Thêm URL để bắt đầu.','close':'Đóng','note':'Bản thử nghiệm · Dữ liệu lưu trên máy','remove_note':'Xóa bản ghi và dữ liệu tải dở của VietFetch? Tệp đã hoàn tất sẽ không bị xóa.','link_note':'Nhập URL nguồn của cùng một tài nguyên. URL thay đổi cần SHA-256 kỳ vọng đã khai báo nếu tiếp tục tải phân đoạn.','single_note':'Máy chủ không có range đáng tin cậy: tiếp tục sẽ tải lại từ đầu.','done':'Hoàn tất','unknown':'Không rõ','unlimited':'Không giới hạn'},
 'en':{'library':'LIBRARY','all':'All downloads','active':'Active','queued':'Queued','paused':'Paused','completed':'Completed','attention':'Needs attention','downloads':'Downloads','new':'Add URL','batch':'Batch download','search':'Search file names','file':'File name','status':'Status','progress':'Progress','size':'Size','speed':'Speed','eta':'ETA','details':'DETAILS','none':'Select a download to inspect details.','pause':'Pause','resume':'Resume / Retry','refresh':'Re-enter URL','folder':'Show folder','remove':'Remove record','theme':'Toggle theme','language':'Tiếng Việt','ready':'Ready for real HTTP(S) downloads.','destination':'Destination','checksum':'Expected SHA-256 (optional)','connections':'Connections (1–16)','limit':'Limit KiB/s (0 = unlimited)','start':'Add and download','queue':'Add only','cancel':'Cancel','browse':'Browse…','url':'Source URL','preview':'Preview','confirm':'Confirm downloads','batch_hint':'One URL per line; file[01-10].zip supported (max 100 URLs).','verify':'Verification','probe':'Probing','downloading':'Downloading','pausing':'Pausing','verifying':'Verifying','needs_link':'Link required','error':'Error','mode':'Download mode','source':'Source','reason':'Information','hash':'Calculated SHA-256','no_hash':'Not available','empty':'No downloads yet. Select Add URL to get started.','close':'Close','note':'Preview · Local storage','remove_note':'Remove this record and VietFetch partial data? Completed files will not be deleted.','link_note':'Enter a URL for the same resource. A changed URL requires a previously supplied expected SHA-256 for segmented resume.','single_note':'No reliable range support: resume restarts from byte zero.','done':'Completed','unknown':'Unknown','unlimited':'Unlimited'}}

WORDS['vi'].update({'scheduled':'Đã hẹn giờ','schedule':'Hẹn giờ','schedule_title':'Hẹn giờ tải xuống','schedule_start':'Bắt đầu lúc','schedule_stop':'Dừng lúc (tùy chọn)','schedule_hint':'Lịch một lần, chỉ hoạt động khi VietFetch đang mở. Giữ múi giờ ở cuối thời gian, ví dụ +07:00. Khi đóng ứng dụng, cần xác nhận lại URL và lịch.','schedule_save':'Lưu lịch','schedule_cancel':'Hủy lịch','schedule_manual':'Tiếp tục ngay sẽ hủy lịch đang đặt. Bạn có muốn tiếp tục?','schedule_link':'Nhập URL nguồn để xác nhận lại lịch.','schedule_tz':'Múi giờ hệ thống','schedule_window':'Khung giờ tải','schedule_verifying':'Nếu đang xác minh tệp lúc đến giờ dừng, quá trình xác minh sẽ hoàn tất.'})
WORDS['en'].update({'scheduled':'Scheduled','schedule':'Schedule','schedule_title':'Schedule download','schedule_start':'Start at','schedule_stop':'Stop at (optional)','schedule_hint':'One-time schedule, only while VietFetch is open. Keep the time-zone offset, e.g. +07:00. After closing, re-confirm the URL and schedule.','schedule_save':'Save schedule','schedule_cancel':'Cancel schedule','schedule_manual':'Resume now cancels the schedule. Continue?','schedule_link':'Enter the source URL to re-confirm the schedule.','schedule_tz':'System time zone','schedule_window':'Download window','schedule_verifying':'If final verification is already running at the stop time, it is allowed to finish.'})

WORDS['vi'].update({'settings':'Cài đặt tải','global_limit':'Tổng giới hạn (KiB/s)','retry_count':'Số lần tự thử lại (0–5)','settings_hint':'0 KiB/s = không giới hạn. Giới hạn áp dụng cho tổng dữ liệu ghi của mọi lượt tải. Chỉ tự động thử lại khi gặp lỗi mạng / máy chủ tạm thời.','save':'Lưu','retry_wait':'Chờ thử lại','retry_next':'Thử lại dự kiến','queue_edit':'Nhóm / Ưu tiên','queue_name':'Tên nhóm (tùy chọn)','priority':'Độ ưu tiên','low':'Thấp','normal':'Bình thường','high':'Cao','all_groups':'Tất cả nhóm','ungrouped':'Chưa phân nhóm','queue_hint':'Ưu tiên áp dụng khi chọn lượt tải kế tiếp; không ngắt lượt đang chạy.','global_caption':'Tổng giới hạn','retries':'Đã thử lại'})
WORDS['en'].update({'settings':'Download settings','global_limit':'Global limit (KiB/s)','retry_count':'Automatic retries (0–5)','settings_hint':'0 KiB/s = unlimited. Limit applies to aggregate payload writes. Retry only temporary network/server errors.','save':'Save','retry_wait':'Retry waiting','retry_next':'Next retry (estimated)','queue_edit':'Queue / Priority','queue_name':'Queue name (optional)','priority':'Priority','low':'Low','normal':'Normal','high':'High','all_groups':'All queues','ungrouped':'Ungrouped','queue_hint':'Priority selects the next waiting task; it never interrupts an active task.','global_caption':'Global limit','retries':'Retries'})

WORDS['vi'].update({'browser':'Trình duyệt','browser_review':'Xác nhận URL từ trình duyệt','browser_hint':'Chỉ bật trong phiên hiện tại. Cài tiện ích và đăng ký chương trình kết nối theo hướng dẫn trong README. URL được chuyển qua kết nối cục bộ; không thu thập cookie hoặc mật khẩu. Mọi lượt tải phải được xác nhận trong VietFetch.','browser_on':'Đang bật • Chờ URL được gửi chủ động','browser_off':'Đang tắt','browser_enable':'Bật tiếp nhận','browser_disable':'Tắt tiếp nhận','browser_failed':'Không thể mở kết nối cục bộ.','browser_confirm_hint':'URL từ trình duyệt. Hãy kiểm tra nguồn và chọn nơi lưu trước khi xác nhận.'})
WORDS['en'].update({'browser':'Browser','browser_review':'Review browser link','browser_hint':'Enable for this session only. Install the extension and register its native host using the README. Links travel over local IPC; no cookies or passwords are collected. Confirm each download in VietFetch.','browser_on':'Enabled • Waiting for links you send','browser_off':'Disabled','browser_enable':'Enable handoff','browser_disable':'Disable handoff','browser_failed':'Could not open local connection.','browser_confirm_hint':'Link from browser. Check the source and choose a destination before confirming.'})

WORDS['vi'].update({'category':'Loại tệp','all_types':'Mọi loại tệp','documents':'Tài liệu','images':'Hình ảnh','video':'Video','audio':'Âm thanh','archives':'Tệp nén','applications':'Ứng dụng','other':'Khác','group_action':'Thao tác nhóm','group_pause':'Dừng cả nhóm','group_resume':'Tiếp tục nhóm','group_scope':'Áp dụng toàn bộ nhóm đã chọn, kể cả tệp đang bị ẩn bởi bộ lọc. Dừng nhóm sẽ hủy lịch của các tệp bị dừng. Tiếp tục chỉ áp dụng tệp tạm dừng có URL hợp lệ trong phiên, không có lịch riêng; bỏ qua lỗi, tệp cần URL hoặc tệp tải đơn cần tải lại.','group_confirm':'Thực hiện thao tác trên nhóm này?','group_changed':'Đã gửi lệnh','group_skipped':'Bỏ qua','group_links':'Cần URL','group_review':'Cần xem lại','group_cancelled':'Lịch đã hủy','group_total':'Tổng số tệp'})
WORDS['en'].update({'category':'File type','all_types':'All file types','documents':'Documents','images':'Images','video':'Video','audio':'Audio','archives':'Archives','applications':'Applications','other':'Other','group_action':'Group actions','group_pause':'Pause group','group_resume':'Resume group','group_scope':'Applies to the entire selected group, including filtered-out files. Pausing cancels schedules for affected files. Resume only starts paused files with a known session URL and no pending schedule; skips errors, missing URLs and single-mode partial restarts.','group_confirm':'Apply this action to the entire group?','group_changed':'Commands issued','group_skipped':'Skipped','group_links':'Need URL','group_review':'Need review','group_cancelled':'Schedules cancelled','group_total':'Total files'})

WORDS['vi'].update({
    'app_menu': 'Ứng dụng', 'tray_hide': 'Thu vào khay hệ thống',
    'tray_show': 'Mở VietFetch', 'tray_quit': 'Thoát VietFetch',
    'tray_error': 'Không thể mở khay hệ thống. Cửa sổ VietFetch vẫn mở.',
})
WORDS['en'].update({
    'app_menu': 'Application', 'tray_hide': 'Hide to system tray',
    'tray_show': 'Open VietFetch', 'tray_quit': 'Quit VietFetch',
    'tray_error': 'Could not open the system tray. VietFetch remains open.',
})

WORDS['vi'].update({
    'source_vault': 'URL đã lưu bảo mật', 'source_select': 'Chọn một lượt tải trước.',
    'source_vault_hint': 'Chỉ lưu URL khi bạn chọn Lưu URL hiện tại. VietFetch sẽ dùng kho bảo mật của hệ điều hành.',
    'source_saved': 'Đã lưu URL của lượt tải này.', 'source_unsaved': 'Hãy lưu URL hiện tại để khôi phục tự động.',
    'source_save': 'Lưu URL hiện tại', 'source_forget': 'Quên URL đã lưu', 'source_resume': 'Tải tiếp bằng URL đã lưu',
})
WORDS['en'].update({
    'source_vault': 'Protected source URL', 'source_select': 'Select a download first.',
    'source_vault_hint': 'Select Save current URL to keep this download source in the operating system vault.',
    'source_saved': 'This download has a saved source entry.', 'source_unsaved': 'No source saved.',
    'source_save': 'Save current URL', 'source_forget': 'Forget saved URL', 'source_resume': 'Resume with saved URL',
})

WORDS['vi'].update({
    'update_check': 'Kiểm tra bản cập nhật', 'update_auto': 'Kiểm tra cập nhật khi mở ứng dụng',
    'update_found': 'Đã có VietFetch {version}. Mở trang phát hành trên GitHub?',
    'update_current': 'Chưa có bản VietFetch mới hơn.', 'update_error': 'Không thể kiểm tra cập nhật. Vui lòng thử lại.',
})
WORDS['en'].update({
    'update_check': 'Check for updates', 'update_auto': 'Check for updates at startup',
    'update_found': 'VietFetch {version} is available. Open its GitHub release page?',
    'update_current': 'There is no newer VietFetch release.', 'update_error': 'Could not check for updates. Please try again.',
})

from .storage import app_data
from .browser_bridge import BrowserBridge, Capture, VideoOffer
from . import video
from .compact import Floating, Mini, Completion, open_completed
from .queue_view import queue_window, bind_drag, reorder
from .categories import CATEGORIES, category_for

ASSETS=Path(__file__).resolve().parent/'assets'

def human(n):
    if n is None: return '—'
    n=float(n)
    for unit in ('B','KiB','MiB','GiB','TiB'):
        if n<1024 or unit=='TiB': return f'{n:.0f} {unit}' if unit=='B' else f'{n:.1f} {unit}'
        n/=1024

def eta(seconds):
    if seconds is None or seconds<0: return '—'
    s=int(seconds); return f'{s//3600}:{s%3600//60:02}:{s%60:02}'

WORDS['vi'].update(
    all_action='Thao tác tất cả', all_pause='Dừng tất cả', all_resume='Tiếp tục tất cả',
    all_confirm='Áp dụng cho toàn bộ thư viện, kể cả các lượt tải đang ẩn?',
    all_scope='Áp dụng cho mọi nhóm, kể cả lượt tải đang ẩn. Dừng tất cả sẽ hủy lịch của các lượt bị dừng. Chỉ tiếp tục lượt đã tạm dừng còn URL và không cần tải lại từ đầu.',
    manager='QUẢN LÝ TẢI XUỐNG', preview_version='BẢN THỬ NGHIỆM',
    empty_filter='Không có lượt tải phù hợp. Hãy xóa bộ lọc hoặc đổi từ khóa.',
    reset='Xóa bộ lọc', single='Một luồng', ranged='Chia đoạn',
    paste='Dán URL', bad_clipboard='Không tìm thấy URL HTTP hoặc HTTPS hợp lệ trong bộ nhớ tạm.',
    updated='Danh sách đã thay đổi. Vui lòng kiểm tra và xác nhận lại.',
    added='Đã thêm {count}/{total} lượt tải.', files='tệp', closing='Đang đóng an toàn…',
    single_note='Máy chủ không hỗ trợ tải theo đoạn ổn định. Tiếp tục sẽ tải lại từ đầu.',
    start='Tải ngay', queue='Tải sau', resume='Tiếp tục', language='Ngôn ngữ · EN',
    note='Bản thử nghiệm · Dữ liệu lưu trên máy',
    copy_path='Sao chép đường dẫn', panel='Chi tiết', retry_action='Thử lại',
)
WORDS['en'].update(
    all_action='Manage all', all_pause='Pause all', all_resume='Resume all',
    all_confirm='Apply to the entire library, including hidden downloads?',
    all_scope='All groups, including hidden downloads. Pausing cancels schedules for affected downloads. Resume skips missing URLs, scheduled items and transfers requiring a restart.',
    manager='DOWNLOAD MANAGER', preview_version='PREVIEW',
    empty_filter='No matching downloads. Clear filters or change your search.',
    reset='Clear filters', single='Single stream', ranged='Segmented',
    paste='Paste URL', bad_clipboard='No valid HTTP or HTTPS URL on the clipboard.',
    updated='Preview updated. Confirm again.', added='Added {count}/{total} downloads.',
    files='files', closing='Closing safely…', copy_path='Copy path', panel='Details',
    retry_action='Retry',
)


WORDS['vi'].update(monitor='Tiến trình', segments='Tiến độ từng đoạn', average_speed='Tốc độ trung bình',
                   monitor_hint='Đóng cửa sổ này không làm dừng lượt tải.', await_data='Đang chờ dữ liệu…',
                   queue_edit='Nhóm tải', refresh='Đổi URL', folder='Thư mục', remove='Xóa bản ghi')
WORDS['en'].update(monitor='Progress', segments='Segment progress', average_speed='Average speed',
                   monitor_hint='Closing this window does not stop the download.', await_data='Waiting for data…',
                   queue_edit='Queue', refresh='New URL', folder='Folder', remove='Remove', resume='Resume')


WORDS['vi'].update(organize='Chia thư mục theo loại tệp', selected_count='Đã chọn {n} lượt tải',
    selected_pause='Tạm dừng {n} lượt đã chọn? Lịch của các lượt bị dừng sẽ bị hủy.',
    selected_resume='Tiếp tục {n} lượt đã chọn? Bỏ qua lượt cần URL, có lịch riêng hoặc cần tải lại.',
    selected_hint='Dùng Tạm dừng hoặc Tiếp tục trên thanh công cụ để xử lý các lượt đã chọn.')
WORDS['en'].update(organize='Group files into category folders', selected_count='{n} downloads selected',
    selected_pause='Pause {n} selected downloads? Their schedules will be cancelled.',
    selected_resume='Resume {n} selected downloads? Skip missing links, schedules and restarts.',
    selected_hint='Use Pause or Resume on the toolbar to manage this selection.')


WORDS['vi'].update(queue_edit='Hàng đợi', queue_title='Hàng đợi và tốc độ', cap='Giới hạn',
    speed_edit='Đổi giới hạn', group_col='Nhóm', scheduled_at='Giờ bắt đầu',
    gap='Khoảng cách giữa các lượt (phút)', minutes='phút',
    bulk_time='Theo thứ tự từ trên xuống. Giờ dừng áp dụng chung và phải sau lượt cuối. Lịch mới thay thế lịch cũ.',
    keep_fields='Chỉ các mục được đánh dấu mới thay đổi. Giới hạn áp dụng riêng cho từng lượt, kể cả khi đang tải.',
    selected_hint='Chọn Hàng đợi để đổi nhóm, ưu tiên hoặc tốc độ. Chọn Hẹn giờ để đặt lịch chung.',
    missing_urls='Một số lượt thiếu URL. Hãy nhập lại URL cho từng lượt trước khi hẹn giờ chung.')
WORDS['en'].update(queue_title='Queue and speed', cap='Limit', speed_edit='Edit limit', group_col='Group',
    scheduled_at='Start time', gap='Minutes between starts', minutes='min',
    bulk_time='Top to bottom. The shared stop time must follow the last start. Existing schedules will be replaced.',
    keep_fields='Only checked fields change. The limit applies separately to each download, including active transfers.',
    selected_hint='Choose Queue to change groups, priorities or limits. Choose Schedule for a shared window.',
    missing_urls='Some URLs are missing. Re-enter them individually before scheduling these downloads.')


WORDS['vi'].update(
    once='Một lần', daily='Hằng ngày', weekly='Hằng tuần', repeat='Lặp lại',
    schedule_hint='Giữ VietFetch mở. Sau khi khởi động lại, cần xác nhận lại URL và lịch. Mỗi kỳ tải xong sẽ lên lịch bản mới có dấu thời gian.',
    power='Tắt máy khi tải xong', disarm='Hủy tắt máy', power_title='Tắt máy sau khi tải',
    power_ask='Tắt máy sau khi hoàn tất {n} lượt tải trong phiên này? VietFetch sẽ đếm ngược 60 giây. Hãy lưu công việc trong các ứng dụng khác.',
    power_block='Cần ít nhất một lượt tải chưa xong. Hãy xử lý các lượt lỗi, tạm dừng, thiếu URL và lịch lặp trước khi bật.',
    power_cancel='Đã hủy tắt máy vì hàng đợi thay đổi hoặc có lượt chưa hoàn tất đúng điều kiện.',
    power_timer='Đã tải xong. Máy sẽ tắt sau {n} giây. Hãy lưu công việc của bạn.',
    power_fail='Không thể yêu cầu hệ điều hành tắt máy. Hãy kiểm tra quyền hệ thống.')
WORDS['en'].update(
    once='Once', daily='Daily', weekly='Weekly', repeat='Repeat',
    schedule_hint='Keep VietFetch open. Confirm the URL and schedule again after restart. Each successful repeat schedules a new timestamped copy.',
    power='Shut down when done', disarm='Cancel shutdown', power_title='Shutdown after downloads',
    power_ask='Shut down after {n} downloads finish this session? A 60-second countdown will appear. Save work in other apps.',
    power_block='Start a finite queue first. Resolve paused, failed, missing-link and recurring downloads before enabling shutdown.',
    power_cancel='Shutdown cancelled because the queue changed or a download is no longer eligible.',
    power_timer='Downloads complete. Shutting down in {n} seconds. Save your work.',
    power_fail='Could not request shutdown. Check system permissions.')


WORDS['vi'].update(
    login='Mở VietFetch khi đăng nhập máy tính', restore='Khôi phục hàng đợi từ URL đã lưu bảo mật',
    bridge_start='Bật tiếp nhận từ trình duyệt khi mở VietFetch',
    startup_help='Chỉ khôi phục lượt đã lưu URL trong kho hệ điều hành. Lượt tạm dừng hoặc cần tải lại từ đầu vẫn chờ bạn xác nhận.',
    login_error='Không thể cập nhật mục tự khởi động. Kiểm tra quyền và đường dẫn đã đăng ký.',
    recovery='Đã khôi phục {ok} lượt. Cần kiểm tra thêm {skip} lượt trong mục Cần xử lý.',
    review_many='Liên kết từ trình duyệt. Kiểm tra từng URL và thư mục lưu trước khi xác nhận. Mỗi dòng là một URL riêng.',
    browser_hint='Cài tiện ích và đăng ký chương trình kết nối. Bật tiếp nhận tại đây, sau đó bật “Tự động bắt lượt tải” trong tiện ích. Xác nhận trong 90 giây hoặc tiếp tục bằng trình duyệt.',
    schedule_hint='Giữ ứng dụng mở. Sau khi khởi động lại, lịch cần URL đã lưu bảo mật và tùy chọn khôi phục hoặc xác nhận thủ công.')
WORDS['en'].update(
    login='Open VietFetch at sign-in', restore='Restore queue using securely saved URLs',
    bridge_start='Enable browser handoff at startup',
    startup_help='Only URLs saved to the system vault can restart automatically. Paused downloads and single-stream restarts require confirmation.',
    login_error='Cannot change the login entry. Check permissions and registered paths.',
    recovery='Restored {ok} downloads. Review {skip} remaining items under Needs attention.',
    review_many='Review these browser links and destination before confirming. Each line is a literal URL.',
    browser_hint='Install the extension and register the native host. Enable handoff here and turn on automatic capture in the extension. Confirm within 90 seconds or continue in your browser.',
    schedule_hint='Keep the app open. After restart, schedules require a saved URL and queue restoration or manual confirmation.')


WORDS['vi'].update(browser_on='Đang nhận liên kết', browser_off='Đã tắt tiếp nhận',
    capture_title='Tự động bắt lượt tải', capture_setup='Mở trang tiện ích ở trên. Bật chế độ nhà phát triển và tải thư mục đã giải nén. Firefox dùng tiện ích tạm thời trong about:debugging.',
    capture_switch='Bật “Tự động bắt lượt tải” trong tiện ích và cho phép quản lý tải xuống.',
    capture_choice='Chọn Tải ngay hoặc Tải sau trong 90 giây. Nếu bạn đóng cửa sổ hoặc hết giờ, trình duyệt sẽ tải tiếp.',
    capture_scope='Trạng thái bên trên chỉ áp dụng cho ứng dụng VietFetch.')
WORDS['en'].update(browser_on='Listening for links', browser_off='Handoff disabled',
    capture_title='Automatic download capture', capture_setup='Install the extension and register the native host for each browser.',
    capture_switch='Enable automatic capture in the extension and grant permission to manage downloads.',
    capture_choice='Choose a download option within 90 seconds. Closing the window or letting the timer expire resumes the browser download.',
    capture_scope='The status above applies to the VietFetch desktop app only.')
WORDS['vi'].update(in_browser='Dùng trình duyệt', captured='Trình duyệt đang tạm dừng. Còn {n} giây để chọn VietFetch. Đóng cửa sổ để tiếp tục trong trình duyệt.')
WORDS['en'].update(in_browser='Use browser', captured='Browser download paused. Choose VietFetch within {n} seconds. Close to resume in your browser.')


def repeat_key(days):
    return {1:'daily',7:'weekly'}.get(days,'once')


def default_order(rows, view):
    if view == 'queued':
        return sorted(rows, key=lambda r: (r['state'] == 'retry_wait', -r['priority'], r.get('queue_rank') is None, r.get('queue_rank') or 0, r['created'], r.get('insertion_order',0), r['id']))
    if view == 'scheduled':
        return sorted(rows, key=lambda r: (r['scheduled_at'], -r['priority'], r['created'], r['id']))
    return rows


def sort_value(row, column, translate):
    total, done = row['total'], row['downloaded']
    speed = row.get('speed', 0) if row['state'] == 'downloading' else 0
    if column == 'received':
        return done
    if column == 'created_on':
        return row['created']
    if column == 'saved_in':
        return Path(row['target']).parent.name.casefold()
    if column == 'priority':
        return row['priority']
    if column == 'scheduled_at':
        return row['scheduled_at']
    if column == 'cap':
        return row['speed_limit'] or None
    if column == 'group_col':
        return row['queue_name'].casefold() or None
    if column == 'file':
        return row['name'].casefold()
    if column == 'status':
        return translate(row['state']).casefold()
    if column == 'progress':
        return 1 if row['state'] == 'completed' else done / total if total else None
    if column == 'size':
        return total
    if column == 'speed':
        return speed or None
    if column == 'eta' and speed and total is not None:
        return max(0, total - done) / speed
    return None


def sorted_downloads(rows, column, descending, translate):
    if not column:
        return rows
    known, missing = [], []
    for row in rows:
        value = sort_value(row, column, translate)
        if value is None:
            missing.append(row)
        else:
            known.append((value, row))
    known.sort(key=lambda pair: pair[0], reverse=descending)
    return [row for _, row in known] + missing


WORDS['vi'].update(rules='Quy tắc thư mục', received='Đã tải', saved_in='Thư mục', created_on='Ngày thêm',
    balance='Cân bằng phân đoạn cho tệp lớn khi tốc độ các kết nối không đều',
    duplicate='Liên kết đã có trong danh sách', allow_copy='Vẫn tạo thêm một bản tải',
    skip_dupes='Bỏ qua liên kết đã có trong danh sách', skipped_urls='Đã bỏ qua {n} liên kết có sẵn')
WORDS['en'].update(rules='Folder rules', received='Received', saved_in='Folder', created_on='Date added',
    balance='Balance large file segments when connections have uneven speeds',
    duplicate='This link is already in your list', allow_copy='Download another copy',
    skip_dupes='Skip links already in the list', skipped_urls='Skipped {n} existing links')


WORDS['vi'].update(full_table='Đủ cột', fit_table='Vừa cửa sổ', overview='Đang hiển thị',
                   unknown_total='Chưa rõ tổng dung lượng', search='Tìm kiếm')
WORDS['en'].update(full_table='All columns', fit_table='Fit window', overview='In view',
                   unknown_total='Unknown total size', search='Search')


def transfer_summary(rows, translate):
    received = sum(r['downloaded'] or 0 for r in rows)
    total = sum(r['total'] or 0 for r in rows)
    if not rows:
        return '—', 0
    if any(r['total'] is None for r in rows):
        return f"{human(received)} · {translate('unknown_total')}", 0
    pct = min(100, received * 100 / total) if total else 0
    return f'{human(received)} / {human(total)}   ·   {pct:.1f}%', pct


class App:
    def __init__(self,root,engine,lang='vi',theme='light'):
        self.root=root; self.engine=engine; self.lang=lang; self.theme=theme; self.filter='all'; self.closing=False
        self.finish_plan = None
        self.power_window = None
        self.sort_column = None
        self.descending = False
        self.hidden_columns = set()
        self.rates = {}
        self.full_table = False
        self.show_details = True
        self.history = History()
        self.mini = self.toast = self.queue_render = self.browser_window = None
        self.render_statistics = None
        layout.restore(self)
        self.bridge=None; self.search=tk.StringVar(); self.queue_filter=None; self.category_filter=None; self.current={}; self.selected=None; self.root.title(f'VietFetch {__version__}'); self.root.geometry('1240x760'); self.root.minsize(1000,650)
        self.poll_after = self.update_after = None
        self.update_queue = SimpleQueue()
        self.update_pending = False
        self.update_interactive = False
        self.update_auto = tk.BooleanVar(self.root, value=self.engine.automatic_update_check())
        self.tray = None
        self.tray_ready = False
        self.tray_started = 0
        self.root.protocol('WM_DELETE_WINDOW',self.close)
        self.root.bind('<Destroy>', self._on_destroy, add='+')
        self.window_icon=tk.PhotoImage(master=self.root,file=str(ASSETS/'icon-64.png'))
        try:
            self.root.iconphoto(True,self.window_icon)
        except tk.TclError:
            # Native bundle icon remains available on Tk builds without wm iconphoto.
            pass
        self.root.bind_all('<Control-n>',lambda e:self.add_dialog()); self.root.bind_all('<Command-n>',lambda e:self.add_dialog())
        restore, browser = engine.startup_options()
        restored, skipped = engine.restore_queue() if restore else (0,0)
        self.build()
        if browser:
            try:
                self.bridge = BrowserBridge(engine.data_dir)
            except (OSError,ValueError):
                messagebox.showwarning('VietFetch',self.t('browser_failed'),parent=root)
        if skipped:
            messagebox.showinfo('VietFetch',self.t('recovery').format(ok=restored,skip=skipped),parent=root)
        self.poll_after = self.root.after(150, self.poll)
        self.update_after = self.root.after(1200, self._check_updates_at_startup) if self.update_auto.get() else None
    def t(self,key): return WORDS[self.lang].get(key,key)
    def status(self,state): return self.t('probe' if state=='probing' else state)
    def build(self):
        mini_key = self.mini.key if self.mini else None
        opened = tuple(getattr(self, 'monitors', {}))
        self.monitors = {}
        for child in self.root.winfo_children(): child.destroy()
        c=self.c=PALETTES[self.theme]; self.root.configure(bg=c['bg'])
        s=ttk.Style(self.root); s.theme_use('clam')
        s.configure('.',font=('TkDefaultFont',10),background=c['bg'],foreground=c['text'])
        s.configure('TFrame',background=c['bg']); s.configure('Panel.TFrame',background=c['panel']); s.configure('Side.TFrame',background=c['side'])
        s.configure('TLabel',background=c['bg'],foreground=c['text']); s.configure('Muted.TLabel',foreground=c['muted']); s.configure('Panel.TLabel',background=c['panel']); s.configure('Side.TLabel',background=c['side']); s.configure('Heading.TLabel',font=('TkDefaultFont',19,'bold'))
        s.configure('TButton',padding=(10,9),background=c['panel'],foreground=c['text'],bordercolor=c['line'],lightcolor=c['panel'],darkcolor=c['panel'])
        s.map('TButton',background=[('active',c['selected']),('disabled',c['bg'])],foreground=[('disabled',c['muted'])])
        s.configure('Primary.TButton',background=c['primary'],foreground=c['on'],bordercolor=c['primary'],lightcolor=c['primary'],darkcolor=c['primary'],font=('TkDefaultFont',10,'bold'))
        s.map('Primary.TButton',background=[('disabled',c['side']),('active',c['primary'])],
              foreground=[('disabled',c['muted']),('active',c['on'])],
              bordercolor=[('disabled',c['line'])],lightcolor=[('disabled',c['side'])],
              darkcolor=[('disabled',c['side'])])
        s.configure('Tool.TButton', padding=(2,6), width=1, font=('TkDefaultFont', 9))
        s.configure('Nav.TButton',padding=(7,3)); s.configure('Nav.Primary.TButton',padding=(7,3))
        s.configure('Treeview',background=c['panel'],fieldbackground=c['panel'],foreground=c['text'],rowheight=38,borderwidth=0)
        s.configure('Treeview.Heading',bordercolor=c['line'],lightcolor=c['side'],darkcolor=c['side'],background=c['side'],foreground=c['text'],font=('TkDefaultFont',10,'bold'),padding=8)
        s.map('Treeview',background=[('selected',c['selected'])],foreground=[('selected',c['text'])])
        s.configure('TEntry',fieldbackground=c['panel'],foreground=c['text'],insertcolor=c['text'],padding=7)
        s.configure('TCombobox',fieldbackground=c['panel'],foreground=c['text'],background=c['side'],arrowcolor=c['text'],padding=5)
        s.map('TCombobox',fieldbackground=[('readonly',c['panel'])],foreground=[('readonly',c['text'])])
        self.root.option_add('*TCombobox*Listbox.background',c['panel']); self.root.option_add('*TCombobox*Listbox.foreground',c['text']); self.root.option_add('*TCombobox*Listbox.selectBackground',c['selected']); self.root.option_add('*TCombobox*Listbox.selectForeground',c['text'])
        s.configure('Vertical.TScrollbar',background=c['side'],troughcolor=c['panel'],bordercolor=c['line'],arrowcolor=c['muted'],lightcolor=c['side'],darkcolor=c['side']); s.configure('Horizontal.TScrollbar',background=c['side'],troughcolor=c['panel'],bordercolor=c['line'],arrowcolor=c['muted'],lightcolor=c['side'],darkcolor=c['side'])
        s.configure('Horizontal.TProgressbar',background=c['primary'],troughcolor=c['line'],bordercolor=c['line'],lightcolor=c['primary'],darkcolor=c['primary'])
        base=ttk.Frame(self.root); base.pack(fill='both',expand=True)
        side=ttk.Frame(base,style='Side.TFrame',width=198,padding=(14,12)); side.pack(side='left',fill='y'); side.pack_propagate(False)
        self.brand_image=tk.PhotoImage(master=self.root,file=str(ASSETS/f'lockup-{self.theme}.png'))
        self.brand_label=ttk.Label(side,text='VietFetch',image=self.brand_image,style='Side.TLabel',compound='none')
        self.brand_label.pack(anchor='w',pady=(0,3))
        if sys.platform in ('win32', 'darwin', 'linux'):
            menu = tk.Menu(self.root, tearoff=False)
            app_menu = tk.Menu(menu, tearoff=False)
            app_menu.add_command(label='Khôi phục liên kết…' if self.lang=='vi' else 'Restore links…', command=self.relink_dialog)
            app_menu.add_command(label=self.t('source_vault'), command=self.vault_dialog)
            if sys.platform != 'linux':
                app_menu.add_command(label=self.t('tray_hide'), command=self.hide_to_tray)
            app_menu.add_separator()
            app_menu.add_command(label=self.t('update_check'), command=self.check_updates)
            app_menu.add_checkbutton(label=self.t('update_auto'), variable=self.update_auto, command=self.save_update_preference)
            app_menu.add_separator()
            app_menu.add_command(label=self.t('tray_quit'), command=self.close)
            menu.add_cascade(label=self.t('app_menu'), menu=app_menu)
            self.root.configure(menu=menu)
        ttk.Label(side,text=self.t('manager'),style='Side.TLabel',font=('TkDefaultFont',8)).pack(anchor='w',pady=(0,8))
        ttk.Label(side,text=self.t('library'),style='Side.TLabel',font=('TkDefaultFont',9,'bold')).pack(anchor='w',pady=(0,10))
        self.nav={}
        for key in ('all','active','queued','scheduled','paused','completed','attention'):
            b=ttk.Button(side,text=self.t(key),command=lambda k=key:self.set_filter(k)); b.pack(fill='x',pady=2); self.nav[key]=b
        s.configure('Transfer.TNotebook', background=c['bg'], bordercolor=c['line'],
                    lightcolor=c['line'], darkcolor=c['line'])
        s.configure('Transfer.TNotebook.Tab', padding=(12,5), foreground=c['text'],
                    background=c['side'], bordercolor=c['line'], lightcolor=c['line'], darkcolor=c['line'])
        s.map('Transfer.TNotebook.Tab', background=[('selected',c['primary']),('active',c['selected'])],
              foreground=[('selected',c['on']),('active',c['text'])])
        s.configure('Move.TButton',padding=(6,1))
        s.configure('Width.TSpinbox',fieldbackground=c['panel'],foreground=c['text'],background=c['side'],
                    arrowcolor=c['text'],insertcolor=c['text'],padding=2)
        s.configure('Column.TCheckbutton', background=c['bg'], foreground=c['text'])
        s.map('Column.TCheckbutton', background=[('active',c['selected'])])
        ttk.Label(side,text=self.t('category').upper(),style='Side.TLabel',
                  font=('TkDefaultFont',9,'bold')).pack(anchor='w',pady=(10,4))
        self.types = {}
        def filter_type(key):
            self.category_combo.current(0 if key == self.category_filter else self.category_values.index(key))
            self.select_category()
        for key in ('documents','video','audio','applications'):
            button = ttk.Button(side,command=lambda name=key: filter_type(name))
            button.pack(fill='x',pady=1)
            self.types[key] = button
        ttk.Frame(side,style='Side.TFrame').pack(fill='both',expand=True)
        ttk.Button(side,text=self.t('settings'),style='Nav.TButton',command=self.settings_dialog).pack(fill='x',pady=2)
        ttk.Button(side,text=self.t('theme'),style='Nav.TButton',command=self.toggle_theme).pack(fill='x',pady=2)
        self.language_button=ttk.Button(side,text=self.t('language'),style='Nav.TButton',command=self.toggle_language); self.language_button.pack(fill='x',pady=2)
        self.side_version = ttk.Label(
            side, text=f"VietFetch {__version__} RC10", style='Side.TLabel',
            font=('TkDefaultFont', 8), padding=(0, 2),
        )
        self.side_version.pack(anchor='w', pady=(8, 0))
        def fit_sidebar(event):
            # Reserve room for the language switch and version on short displays.
            vertical = 1 if event.height < 695 else 3
            for child in side.winfo_children():
                if isinstance(child, ttk.Button):
                    child.configure(padding=(7, vertical))
        side.bind('<Configure>', fit_sidebar)
        main=ttk.Frame(base,padding=(22,20,20,14)); main.pack(side='left',fill='both',expand=True)
        top=ttk.Frame(main); top.pack(fill='x')
        ttk.Label(top,text=self.t('downloads'),style='Heading.TLabel').pack(side='left')
        ttk.Button(top,text='+ '+self.t('new'),style='Primary.TButton',command=self.add_dialog).pack(side='right')
        ttk.Button(top,text=self.t('batch'),command=self.batch_dialog).pack(side='right',padx=7)
        self.browser_button=ttk.Button(top,text=self.t('browser'),command=self.browser_dialog); self.browser_button.pack(side='right')
        summary_row = ttk.Frame(main)
        summary_row.pack(fill='x',pady=(4,8))
        self.power_button = ttk.Button(summary_row, text=self.t('disarm' if self.finish_plan else 'power'),
                                       command=self.toggle_shutdown,style='Nav.TButton')
        self.power_button.pack(side='right')
        ttk.Button(summary_row,text='Thứ tự tải' if self.lang=='vi' else 'Order',style='Nav.TButton',
                   command=lambda:queue_window(self,default_order,human)).pack(side='right',padx=(6,0))
        ttk.Button(summary_row,text=self.t('rules'),command=lambda:open_rules(self),style='Nav.TButton').pack(side='right',padx=6)
        ttk.Button(summary_row, text='Cột…' if self.lang=='vi' else 'Columns…',
                   style='Nav.TButton', command=lambda: choose_columns(self)).pack(side='right')
        self.restore_button=ttk.Button(summary_row,style='Nav.TButton',command=self.relink_dialog)
        self.summary=ttk.Label(summary_row,text='',style='Muted.TLabel'); self.summary.pack(side='left')
        build_toolbar(self, main)
        body=ttk.Frame(main); body.pack(fill='both',expand=True)
        table=ttk.Frame(body); table.pack(side='left',fill='both',expand=True)
        searchbar=ttk.Frame(table); searchbar.pack(fill='x',pady=(0,10)); ttk.Label(searchbar,text=self.t('search'),style='Muted.TLabel').pack(side='left',padx=(0,10)); entry=ttk.Entry(searchbar,textvariable=self.search,width=6); entry.pack(side='left',fill='x',expand=True); entry.bind('<KeyRelease>',lambda e:self.refresh())
        ttk.Button(searchbar, text=self.t('reset'), command=self.clear_filters).pack(side='right', padx=(6, 0))
        entry.bind('<Escape>', lambda event: self.clear_filters())
        self.root.bind('<Control-f>', lambda event: entry.focus_set())
        if sys.platform == 'darwin':
            self.root.bind('<Command-f>', lambda event: entry.focus_set())
        ttk.Button(top, text=self.t('panel'), command=self.toggle_details).pack(side='right', padx=6)
        groups=ttk.Frame(table); groups.pack(fill='x',pady=(0,8))
        ttk.Label(groups,text=self.t('queue_name').split(' (')[0],style='Muted.TLabel').pack(side='left',padx=(0,10))
        self.group_combo=ttk.Combobox(groups,state='readonly',width=7); self.group_combo.pack(side='left',fill='x',expand=True); self.group_combo.bind('<<ComboboxSelected>>',self.select_group)
        self.group_action_button=ttk.Button(groups,text=self.t('group_action'),command=self.group_action_dialog); self.group_action_button.pack(side='right',padx=(6,0))
        self.layout_button = ttk.Button(groups, command=self.toggle_columns, width=12)
        self.layout_button.pack(side='right',padx=(6,0))
        self.category_values=[None,*CATEGORIES]
        self.category_combo=ttk.Combobox(searchbar,state='readonly',width=15,values=[self.t('all_types')]+[self.t(k) for k in CATEGORIES]); self.category_combo.pack(side='right',padx=(6,0)); self.category_combo.current(self.category_values.index(self.category_filter)); self.category_combo.bind('<<ComboboxSelected>>',self.select_category)

        frame=ttk.Frame(table,style='Panel.TFrame'); self.table_frame=frame; frame.pack(fill='both',expand=True)
        cols=('file','status','progress','size','speed','eta','priority','group_col','cap','scheduled_at','received','saved_in','created_on'); self.tree=ttk.Treeview(frame,columns=cols,show='headings',selectmode='extended',height=7)
        for tag,color in [('downloading',c['primary']), ('paused',c['muted']), ('error',c['danger']),
                          ('needs_link',c['danger']), ('completed','#26744A' if self.theme=='light' else '#89DDA7')]:
            self.tree.tag_configure(tag,foreground=color)
        for name,width,minw in zip(cols,[210,138,150,108,104,88,115,120,120,210,110,158,165],[115,105,138,94,88,75,90,85,95,170,90,100,145]):
            self.tree.heading(name,text=self.heading(name),command=lambda col=name:self.sort_by(col)); self.tree.column(name,width=width,minwidth=minw,stretch=name=='file',anchor='w' if name in ('file','status','group_col','saved_in') else 'e')
        scroll=ttk.Scrollbar(frame,orient='vertical',command=self.tree.yview); self.tree.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); hscroll=ttk.Scrollbar(frame,orient='horizontal',command=self.tree.xview); self.tree.configure(xscrollcommand=hscroll.set); hscroll.pack(side='bottom',fill='x'); self.tree.pack(side='left',fill='both',expand=True)
        self.hscroll = hscroll
        self.tree.bind('<Button-3>', self.context_menu)
        if sys.platform == 'darwin':
            self.tree.bind('<Button-2>', self.context_menu)
            self.tree.bind('<Control-Button-1>', self.context_menu)
        self.tree.bind('<Return>', lambda event: self.open_monitor())
        self.tree.bind('<Control-a>', self.select_visible)
        if sys.platform == 'darwin':
            self.tree.bind('<Command-a>', self.select_visible)
        self.tree.bind('<Delete>', lambda event: self.buttons['remove'].invoke())
        self.tree.bind('<space>', self.toggle_transfer)
        self.tree.bind('<Double-Button-1>', self.double_click)
        self.tree.tag_configure('stripe', background='#F3F8F8' if self.theme=='light' else '#182628')
        self.tree.bind('<Configure>', self.fit_columns)
        self.bars = RowBars(self, scroll, hscroll)
        layout.bind_resize(self)
        bind_drag(self.tree,lambda:self.filter=='queued' and not self.sort_column,
                  lambda src,dst:reorder(self,src,dst) or self.root.bell())
        self.column_view = None
        self.rendered_rows = {}
        self.tree.bind('<<TreeviewSelect>>',self.on_select)
        self.empty=ttk.Label(table,text=self.t('empty'),style='Muted.TLabel',wraplength=450); self.empty.pack(anchor='w',pady=10)
        detail=ttk.Frame(body,style='Panel.TFrame',padding=16,width=255); detail.pack(side='right',fill='y',padx=(12,0),before=table); detail.pack_propagate(False); self.detail_panel=detail
        ttk.Label(detail,text=self.t('details'),style='Panel.TLabel',font=('TkDefaultFont',9,'bold')).pack(anchor='w',pady=(0,18))
        self.detail_name=ttk.Label(detail,text=self.t('none'),style='Panel.TLabel',font=('TkDefaultFont',12,'bold'),wraplength=218); self.detail_name.pack(anchor='w')
        self.bar=ttk.Progressbar(detail,mode='determinate',maximum=100); self.bar.pack(fill='x',pady=(16,10))
        self.graph = Graph(detail, self, human)
        detail_body=ttk.Frame(detail,style='Panel.TFrame'); detail_body.pack(fill='both',expand=True)
        self.detail=tk.Text(detail_body,wrap='word',height=12,borderwidth=0,highlightthickness=0,bg=c['panel'],fg=c['text'],font=('TkDefaultFont',10),state='disabled'); ds=ttk.Scrollbar(detail_body,orient='vertical',command=self.detail.yview); self.detail.configure(yscrollcommand=ds.set); ds.pack(side='right',fill='y'); self.detail.pack(side='left',fill='both',expand=True)
        band = ttk.Frame(main, style='Panel.TFrame', padding=(12,8))
        band.pack(side='bottom', fill='x', pady=(10,0), before=body)
        ttk.Button(band,text='Thống kê' if self.lang=='vi' else 'Statistics',style='Nav.TButton',
                   command=lambda: open_statistics(self,human)).pack(side='right',padx=(12,0))
        self.footer = ttk.Label(band, style='Panel.TLabel')
        self.footer.pack(side='left')
        self.totals = ttk.Label(band, style='Panel.TLabel', font=('TkDefaultFont',10,'bold'))
        self.totals.pack(side='right')
        self.total_bar = ttk.Progressbar(band, maximum=100, length=90)
        self.total_bar.pack(side='right', fill='x', expand=True, padx=14)
        self.table_container = table
        if not self.show_details:
            detail.pack_forget()
        self.refresh()

        for download_id in opened:
            self.open_monitor(download_id)

        if mini_key:
            self.open_mini(mini_key)

    def open_mini(self,key=None):
        key = key or self.selected
        if self.closing or key not in self.current:
            return
        if self.mini:
            self.mini.destroy()
        win = self.mini = Mini(self,key,human,eta)
        def clear(event):
            if event.widget is win and self.mini is win:
                self.mini = None
        win.bind('<Destroy>',clear,add='+')
        return win

    def show_completed(self,rows):
        if self.toast:
            self.toast.destroy()
        self.toast = Completion(self,rows,human)
        return self.toast

    def open_monitor(self, download_id=None):
        download_id = download_id or self.selected
        if self.closing or download_id not in self.current:
            return
        window = self.monitors.get(download_id)
        if window is None or not window.winfo_exists():
            window = TransferWindow(self, download_id, human, eta)
            self.monitors[download_id] = window
            def forget(event):
                if event.widget is window and self.monitors.get(download_id) is window:
                    self.monitors.pop(download_id, None)
            window.bind('<Destroy>', forget, add='+')
        window.deiconify()
        window.lift()

    def modal_open(self):
        return any(isinstance(w, tk.Toplevel) and not isinstance(w, (TransferWindow,Floating))
                   for w in self.root.winfo_children())

    def toggle_details(self):
        self.show_details = not self.show_details
        layout.remember(self)
        if self.show_details:
            self.detail_panel.pack(side='right', fill='y', padx=(12, 0), before=self.table_container)
        else:
            self.detail_panel.pack_forget()

    def toggle_columns(self):
        self.full_table = not self.full_table
        layout.remember(self)
        self.fit_columns()
        self.tree.xview_moveto(0)

    def fit_columns(self, event=None):
        if not self.column_view:
            return
        self.layout_button.configure(text=self.t('fit_table' if self.full_table else 'full_table'))
        columns = tuple(k for k in (self.preferred_order or self.column_order) if k not in self.hidden_columns)
        self.bars.schedule()
        width_px = self.tree.winfo_width()
        if self.full_table:
            for key in columns:
                self.tree.column(key,stretch=False,width=self.widths.get(key,layout.DEFAULTS[key]))
        else:
            # Reserve room for the filename. Always expose the primary status or
            # schedule, then show only complete columns in priority order.
            # Tk 8.6 can leave the initial 210 px width in place when the
            # displaycolumns set changes after mapping (notably on Aqua).
            compact = width_px < 560
            narrow = {'status':114,'progress':138,'speed':94} if compact else {}
            for key in columns[1:]:
                self.tree.column(key,width=self.widths.get(key,narrow.get(key,layout.DEFAULTS[key])))
            reserve = 115 if compact else 150
            remaining = width_px - reserve - 4
            chosen = ['file']
            for name in columns[1:]:
                width = self.tree.column(name, 'width')
                if width > remaining:
                    break
                chosen.append(name)
                remaining -= width
            columns = tuple(chosen)
            self.tree.column('file', stretch=False, width=max(115, reserve+remaining))
        if self.full_table and not self.hscroll.winfo_manager():
            self.hscroll.pack(side='bottom',fill='x',before=self.tree)
        elif not self.full_table and self.hscroll.winfo_manager():
            self.hscroll.pack_forget()
        if tuple(self.tree['displaycolumns']) != columns:
            self.tree.configure(displaycolumns=columns)
            if not self.full_table:
                self.tree.xview_moveto(0)
            if self.sort_column and self.sort_column not in columns:
                self.sort_column, self.descending = None, False
                for key in self.column_order:
                    self.tree.heading(key, text=self.t(key))
                self.refresh()

    def clear_filters(self):
        self.search.set('')
        self.filter = 'all'
        self.queue_filter = self.category_filter = None
        self.category_combo.current(0)
        self.refresh()

    def heading(self, column):
        if self.sort_column != column:
            return self.t(column)
        return self.t(column) + (' ▼' if self.descending else ' ▲')

    def sort_by(self, column):
        if column != self.sort_column:
            self.sort_column, self.descending = column, False
        elif not self.descending:
            self.descending = True
        else:
            self.sort_column, self.descending = None, False
        for key in self.tree['columns']:
            self.tree.heading(key, text=self.heading(key))
        self.refresh()

    def toggle_transfer(self, event):
        for key in ('resume', 'pause', 'refresh'):
            if self.buttons[key].instate(['!disabled']):
                self.buttons[key].invoke()
                break
        return 'break'

    def double_click(self, event):
        row = self.tree.identify_row(event.y)
        if row and row == self.selected and self.tree.identify_region(event.x, event.y) == 'cell':
            if self.current[row]['state'] == 'completed':
                self.show_folder()
            else:
                self.open_monitor(row)
            return 'break'

    def context_menu(self, event):
        if self.tree.identify_region(event.x, event.y) == 'heading':
            choose_columns(self)
            return 'break'
        row = self.tree.identify_row(event.y)
        if not row or row not in self.current:
            return 'break'
        if row not in self.tree.selection():
            self.tree.selection_set(row)
        self.tree.focus(row)
        self.on_select()
        previous = getattr(self, 'row_menu', None)
        if previous is not None and previous.winfo_exists():
            previous.destroy()
        menu = self.row_menu = tk.Menu(self.tree, tearoff=False)
        def execute(key):
            if row in self.tree.selection() and row in self.current:
                self.buttons[key].invoke()
        if len(self.tree.selection())==1:
            menu.add_command(label='Cửa sổ nổi' if self.lang=='vi' else 'Mini window',command=lambda:self.open_mini(row))
            if self.current[row]['state']=='completed':
                item = self.current[row]
                menu.add_command(label='Mở tệp…' if self.lang=='vi' else 'Open file…',
                                 command=lambda:open_completed(self,item,self.root))
        missing = tuple(k for k in self.tree.selection() if k in self.current and self.current[k]['state']=='needs_link')
        if missing:
            menu.add_command(label='Khôi phục liên kết…' if self.lang=='vi' else 'Restore links…',
                             command=lambda:self.relink_dialog(scope=missing))
        for key in ('monitor', 'resume', 'pause', 'refresh', 'schedule', 'queue_edit', 'folder', 'remove'):
            if len(self.tree.selection()) > 1 and key not in ('pause','resume','queue_edit','schedule'):
                continue
            if key in ('schedule', 'folder', 'remove'):
                menu.add_separator()
            if key == 'folder':
                path = self.current[row]['target']
                menu.add_command(label=self.t('copy_path'), command=lambda: self.copy_path(path))
            button = self.buttons[key]
            menu.add_command(label=button.cget('text'), state=button.cget('state'),
                             command=lambda k=key: execute(k))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            if sys.platform in ('win32', 'darwin'):
                menu.grab_release()
        return 'break'

    def copy_path(self, path):
        self.root.clipboard_clear()
        self.root.clipboard_append(path)

    def select_group(self,event=None):
        i=self.group_combo.current()
        self.queue_filter=self.group_values[i] if 0 <= i < len(self.group_values) else None
        self.refresh()
    def select_category(self,event=None):
        i=self.category_combo.current()
        self.category_filter=self.category_values[i] if 0 <= i < len(self.category_values) else None
        self.refresh()
    def group_action_dialog(self):
        if self.closing:return
        group=self.queue_filter
        scope = 'all_' if group is None else 'group_'
        w=self.dialog(self.t(scope+'action'),650,410); w.minsize(600,350)
        f=ttk.Frame(w,padding=20); f.pack(fill='both',expand=True)
        ttk.Label(f,text=self.t('all_groups') if group is None else group or self.t('ungrouped'),style='Heading.TLabel',wraplength=560).pack(anchor='w')
        count=sum(r['queue_name']==group for r in self.engine.list())
        ttk.Label(f,text=f"{self.t('group_total')}: {count}",style='Muted.TLabel').pack(anchor='w',pady=(6,12))
        ttk.Label(f,text=self.t(scope+'scope'),wraplength=550).pack(anchor='w',fill='x')
        result=ttk.Label(f,text='',wraplength=550); result.pack(anchor='w',pady=12)
        def submit(action):
            if not messagebox.askyesno('VietFetch',self.t(scope+'confirm'),parent=w):return
            try:
                r=self.engine.all_action(action) if group is None else self.engine.group_action(group,action); self.refresh()
                result.config(text='  ·  '.join(f"{self.t(label)}: {r[key]}" for label,key in [('group_changed','changed'),('group_skipped','skipped'),('group_links','needs_link'),('group_review','needs_review'),('group_cancelled','schedules_cancelled')]))
            except (DownloadError,OSError,ValueError) as e:result.config(text=diagnostic(e, self.lang))
        buttons=ttk.Frame(f); buttons.pack(side='bottom',fill='x')
        ttk.Button(buttons,text=self.t(scope+'pause'),command=lambda:submit('pause')).pack(side='left')
        ttk.Button(buttons,text=self.t(scope+'resume'),style='Primary.TButton',command=lambda:submit('resume')).pack(side='left',padx=6)
        ttk.Button(buttons,text=self.t('close'),command=w.destroy).pack(side='right')

    def state_matches(self,key,st):
        return key=='all' or (key=='active' and st in ACTIVE and st!='queued') or (key=='attention' and st in ('error','needs_link')) or (key=='queued' and st=='retry_wait') or st==key
    def set_filter(self,key):
        self.filter = key
        self.refresh()
    def toggle_theme(self):
        self.theme = 'dark' if self.theme == 'light' else 'light'
        self._apply_appearance(theme=self.theme)

    def toggle_language(self):
        self.lang = 'en' if self.lang == 'vi' else 'vi'
        self._apply_appearance(lang=self.lang)

    def _apply_appearance(self, **changes):
        self.build()
        try:
            self.engine.save_appearance(**changes)
        except DownloadError:
            message = ('Không thể lưu thay đổi. Lựa chọn này chỉ áp dụng cho phiên hiện tại.'
                       if self.lang == 'vi' else
                       'Could not save this change. It applies only to this session.')
            messagebox.showwarning('VietFetch', message, parent=self.root)
    def matches(self,r,search):
        st=r['state']; f=self.filter
        return self.state_matches(f,st) and (self.queue_filter is None or self.queue_filter==r['queue_name']) and (self.category_filter is None or self.category_filter==category_for(r['name'])) and any(search in value.casefold() for value in (r['name'],r['queue_name'],r['origin'],str(Path(r['target']).parent)))
    def refresh(self):
        rows=self.engine.list(); self.current={r['id']:r for r in rows}
        if self.mini:
            self.mini.render(self.current.get(self.mini.key))
        if self.queue_render:
            self.queue_render()
        self.group_values=[None,'']+sorted({r['queue_name'] for r in rows if r['queue_name']},key=str.casefold)
        if self.queue_filter not in self.group_values: self.queue_filter=None
        choices=[self.t('all_groups'),self.t('ungrouped')]+['# '+v for v in self.group_values[2:]]
        if tuple(self.group_combo.cget('values')) != tuple(choices): self.group_combo.configure(values=choices)
        if self.group_combo.current()!=self.group_values.index(self.queue_filter): self.group_combo.current(self.group_values.index(self.queue_filter))
        self.group_action_button.configure(text=self.t('all_action' if self.queue_filter is None else 'group_action'), state='normal' if rows else 'disabled')
        cap=self.engine.settings()['global_limit']
        sample_active(self, rows)
        self.history.sample(rows)
        if self.render_statistics:
            self.render_statistics()
        type_counts = Counter(category_for(row['name']) for row in rows)
        for key, button in self.types.items():
            button.configure(text=f'{self.t(key)}  {type_counts[key]}',
                             style='Nav.Primary.TButton' if self.category_filter==key else 'Nav.TButton')
        state_counts = Counter(row['state'] for row in rows)
        missing = state_counts['needs_link']
        if missing:
            self.restore_button.configure(text=('Khôi phục' if self.lang=='vi' else 'Restore')+f' ({missing})')
            if not self.restore_button.winfo_manager():
                self.restore_button.pack(side='left',before=self.summary,padx=(0,8))
        elif self.restore_button.winfo_manager():
            self.restore_button.pack_forget()
        active = sum(count for state, count in state_counts.items() if self.state_matches('active', state))
        self.summary_text = f"{len(rows)} {self.t('files')}   ·   {self.t('active')} {active}   ·   {self.t('completed')} {state_counts['completed']}"
        if missing and self.root.winfo_width() < 1170:
            self.summary_text = f"{len(rows)} {self.t('files')}"
        for key, button in self.nav.items():
            count = sum(total for state, total in state_counts.items() if self.state_matches(key, state))
            button.configure(text=f'{self.t(key)}  {count}', style='Nav.Primary.TButton' if key == self.filter else 'Nav.TButton')
        search = self.search.get().casefold()
        visible = [row for row in rows if self.matches(row, search)]
        if self.column_view != self.filter:
            self.column_view = self.filter
            if self.filter == 'queued':
                columns = ('file','priority','group_col','status','cap','progress','size','speed','eta','scheduled_at')
            elif self.filter == 'scheduled':
                columns = ('file','scheduled_at','priority','group_col','cap','progress','size','status','speed','eta')
            else:
                columns = ('file','status','progress','speed','eta','size','received','saved_in',
                           'created_on','priority','group_col','cap','scheduled_at')
            if self.filter in ('queued','scheduled'):
                columns += ('received','saved_in','created_on')
            self.column_order = columns
            self.sort_column, self.descending = None, False
            self.fit_columns()
            self.tree.xview_moveto(0)
            for key in columns:
                self.tree.heading(key, text=self.t(key))
        visible = sorted_downloads(visible, self.sort_column, self.descending, self.status) if self.sort_column else default_order(visible, self.filter)
        speed = sum(r.get('speed', 0) for r in visible if r['state'] == 'downloading')
        count = f"{len(visible)}/{len(rows)} {self.t('files')}"
        limit = human(cap)+'/s' if cap else self.t('unlimited')
        if self.root.winfo_width() < 1200:
            self.footer.config(text=f"{count}  ·  {human(speed)}/s  ·  {self.t('cap')}: {limit}")
        else:
            self.footer.config(text=f"{self.t('overview')} {count}    ·    {self.t('speed')}: {human(speed)}/s    ·    {self.t('global_caption')}: {limit}")
        caption, percentage = transfer_summary(visible, self.t)
        self.totals.configure(text=caption)
        self.total_bar.configure(value=percentage)
        self.empty.configure(text=self.t('empty_filter' if rows else 'empty'))
        order = tuple(row['id'] for row in visible)
        existing = self.tree.get_children()
        ids = set(order)
        stale = set(existing) - ids
        if stale:
            self.tree.delete(*stale)
        displayed = {}
        for index, row in enumerate(visible):
            download_id = row['id']
            total = row['total']
            n = row['downloaded']
            speed = row.get('speed', 0) if row['state'] == 'downloading' else 0
            pct = '100%' if row['state'] == 'completed' else f'{min(100, n * 100 / total):.1f}%' if total else '—'
            values = (
                row['name'], self.status(row['state']), pct, human(total),
                human(speed) + '/s' if speed else '—',
                eta((total - n) / speed) if speed and total is not None else '—',
                self.t(('low','normal','high')[row['priority']+1]),
                row['queue_name'] or self.t('ungrouped'),
                human(row['speed_limit'])+'/s' if row['speed_limit'] else self.t('unlimited'),
                (self.t(repeat_key(row['repeat_days']))+' · ' if row['repeat_days'] else '') +
                (format_time(row['scheduled_at']) or '—'),
                human(n), Path(row['target']).parent.name,
                datetime.fromtimestamp(row['created']).strftime('%d/%m/%Y %H:%M'),
            )
            tags = (row['state'], 'stripe') if index % 2 else (row['state'],)
            displayed[download_id] = (values, tags)
            if download_id not in self.rendered_rows:
                self.tree.insert('', 'end', iid=download_id, values=values, tags=tags)
            elif self.rendered_rows[download_id] != displayed[download_id]:
                self.tree.item(download_id, values=values, tags=tags)
        if existing != order and self.tree.get_children() != order:
            self.tree.set_children('', *order)
        self.rendered_rows = displayed
        if visible:
            self.empty.pack_forget()
        elif not self.empty.winfo_manager():
            self.empty.pack(anchor='w', pady=6, before=self.table_frame)
        selected = self.tree.selection()
        if self.selected in ids and self.selected not in selected:
            self.tree.selection_set(self.selected)
        else:
            self.selected = selected[0] if selected else None
        self.update_detail()
        self.bars.schedule()
        for download_id, window in tuple(self.monitors.items()):
            window.render(self.current.get(download_id))

    def select_visible(self, event=None):
        self.tree.selection_set(*self.tree.get_children())
        self.on_select()
        return 'break'

    def apply_selection(self, action):
        ids = tuple(self.tree.selection())
        if len(ids) < 2:
            return False
        if messagebox.askyesno('VietFetch', self.t('selected_'+action).format(n=len(ids)), parent=self.root):
            def run():
                result = self.engine.selected_action(ids, action)
                labels = [('changed','group_changed'), ('skipped','group_skipped'),
                          ('needs_link','group_links'), ('needs_review','group_review'),
                          ('schedules_cancelled','group_cancelled')]
                messagebox.showinfo('VietFetch', '\n'.join(
                    f'{self.t(label)}: {result[key]}' for key, label in labels), parent=self.root)
            self.action(run)
        return True

    def on_select(self,event=None):
        sel=self.tree.selection(); self.selected=sel[0] if sel else None; self.update_detail()
    def update_detail(self):
        selected = self.tree.selection()
        rates = self.rates.get(self.selected) if len(selected)==1 else None
        if rates:
            if not self.graph.winfo_manager():
                self.graph.pack(fill='x', after=self.bar, pady=(0,8))
            self.graph.show(rates)
        else:
            self.graph.pack_forget()
        if len(selected) > 1:
            states = {self.current[key]['state'] for key in selected}
            for key, button in self.buttons.items():
                enabled = ((key == 'pause' and states.intersection(('queued','scheduled','retry_wait','probing','downloading')))
                           or (key == 'resume' and 'paused' in states)
                           or key == 'queue_edit'
                           or (key == 'schedule' and states <= {'paused','queued','scheduled','error','needs_link','retry_wait'}))
                button.configure(state='normal' if enabled else 'disabled')
            self.buttons['resume'].configure(text=self.t('resume'))
            caption = self.t('selected_count').format(n=len(selected))
            self.summary.configure(text=caption)
            self.detail_name.configure(text=caption)
            sizes, percentage = transfer_summary([self.current[k] for k in selected], self.t)
            self.bar['value'] = percentage
            self.set_detail(sizes + '\n\n' + self.t('selected_hint'))
            return
        self.summary.configure(text=self.summary_text)
        r=self.current.get(self.selected); st=r['state'] if r else None
        enabled={'monitor':r is not None, 'pause':st in ('queued','scheduled','probing','downloading','retry_wait'), 'resume':st in ('paused','scheduled','error','needs_link','retry_wait'), 'refresh':st in ('paused','error','needs_link'), 'schedule':st in ('paused','queued','scheduled','error','needs_link','retry_wait'), 'folder':st=='completed','remove':st in ('paused','error','needs_link','completed','scheduled','retry_wait'), 'queue_edit':r is not None}
        label = {'error':'retry_action', 'needs_link':'resume'}.get(st, 'resume')
        review = video_recovery.can_review(self.engine, r)
        self.buttons['resume'].configure(text=('Kiểm tra lại' if self.lang=='vi' else 'Recheck video') if review else self.t(label))
        if st == 'needs_link': enabled['resume'] = False
        for k,b in self.buttons.items(): b.configure(state='normal' if enabled[k] else 'disabled')
        if not r: self.detail_name.config(text=self.t('none')); self.set_detail(''); self.bar['value']=0; return
        self.detail_name.config(text=r['name']); total=r['total']; n=r['downloaded']; self.bar['value']=100 if st=='completed' else min(100,n*100/total) if total else 0
        verify=(('SHA-256 khớp' if r['expected_hash'] else 'Đã tính SHA-256; chưa có mã đối chiếu') if self.lang=='vi' else ('SHA-256 matched' if r['expected_hash'] else 'SHA-256 calculated; no trusted reference')) if st=='completed' else '—'
        window = (f"\n\n{self.t('schedule_window')}\n{format_time(r['scheduled_at'])}\n→ {format_time(r['stop_at']) or '—'}" if r['scheduled_at'] is not None else '')
        if r['repeat_days']:
            window += f"\n{self.t('repeat')}: {self.t(repeat_key(r['repeat_days']))}"
        queue=f"\n\n{self.t('group_col')}\n{r['queue_name'] or self.t('ungrouped')}\n{self.t('priority')}: {self.t({-1:'low',0:'normal',1:'high'}[r['priority']])}"
        queue += f"\n{self.t('cap')}: " + (human(r['speed_limit'])+'/s' if r['speed_limit'] else self.t('unlimited'))
        retry=f"\n\n{self.t('retries')}: {r['retry_count']}" + (f"\n{self.t('retry_next')}\n{format_time(r['retry_at'])}" if r['retry_at'] is not None else '')
        live = ''
        if st == 'downloading' and r.get('speed'):
            live = f"\n{self.t('speed')}: {human(r['speed'])}/s"
            if total is not None:
                live += f"\n{self.t('eta')}: {eta(max(0,total-n)/r['speed'])}"
        self.set_detail(f"{self.t('status')}\n{self.status(st)}{live}\n\n{self.t('category')}: {self.t(category_for(r['name']))}{window}{queue}{retry}\n\n{self.t('progress')}\n{human(n)} / {human(total)}\n\n{self.t('destination')}\n{r['target']}\n\n{self.t('source')}\n{r['origin']}\n\n{self.t('mode')}\n{self.t(r['mode']) if r['mode'] else '—'} · {r['connections']}\n\n{self.t('verify')}\n{verify}\n\n{self.t('reason')}\n{diagnostic(r['error'], self.lang)}\n\n{self.t('hash')}\n{r['actual_hash'] or '—'}")
    def set_detail(self,text):
        previous=self.detail.get('1.0','end-1c')
        if previous==text:return
        pos=self.detail.yview()[0]; self.detail.configure(state='normal'); self.detail.delete('1.0','end'); self.detail.insert('1.0',text); self.detail.configure(state='disabled'); self.detail.yview_moveto(pos)
    def save_update_preference(self):
        value = self.update_auto.get()
        try:
            self.engine.set_automatic_update_check(value)
        except DownloadError:
            self.update_auto.set(not value)
            messagebox.showerror('VietFetch', self.t('update_error'), parent=self.root)

    def _check_updates_at_startup(self):
        self.update_after = None
        if self.update_auto.get():
            self.check_updates(interactive=False)

    def check_updates(self, interactive=True):
        if self.closing:
            return
        self.update_interactive |= interactive
        if self.update_pending:
            return
        self.update_pending = True

        def fetch():
            try:
                # The current VietFetch preview is on the beta channel.
                release = check_release(__version__, preview=True)
            except (OSError, ValueError, RecursionError):
                self.update_queue.put((False, None))
            else:
                self.update_queue.put((True, release))

        threading.Thread(target=fetch, name='VietFetchUpdateCheck', daemon=True).start()

    def _poll_updates(self):
        if self.root.state() == 'withdrawn' or self.modal_open():
            return
        try:
            ok, release = self.update_queue.get_nowait()
        except Empty:
            return
        self.update_pending = False
        interactive, self.update_interactive = self.update_interactive, False
        if ok and release:
            prompt = self.t('update_found').format(version=release.tag)
            if messagebox.askyesno('VietFetch', prompt, parent=self.root):
                webbrowser.open_new_tab(release.url)
        elif interactive:
            if ok:
                messagebox.showinfo('VietFetch', self.t('update_current'), parent=self.root)
            else:
                messagebox.showerror('VietFetch', self.t('update_error'), parent=self.root)

    def relink_dialog(self, *, scope=None, initial=''):
        from .relink_view import open_relink
        return open_relink(self, human, scope=scope, initial=initial)

    def vault_dialog(self):
        if self.closing:
            return
        download_id = self.selected
        if download_id is None:
            messagebox.showinfo('VietFetch', self.t('source_select'), parent=self.root)
            return
        window = self.dialog(self.t('source_vault'), 680, 290)
        frame = ttk.Frame(window, padding=20)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text=self.current[download_id]['name'], wraplength=500).pack(anchor='w')
        ttk.Label(frame, text=self.t('source_vault_hint'), wraplength=500).pack(anchor='w', pady=12)
        status = ttk.Label(frame, wraplength=500)
        status.pack(anchor='w')
        buttons = ttk.Frame(frame)
        buttons.pack(side='bottom', fill='x')

        def update():
            row = self.engine._get(download_id)
            saved = bool(row['saved_source'])
            status.configure(text=self.t('source_saved' if row['vault_digest'] else 'source_unsaved'))
            save.configure(state='normal' if self.engine.has_source(download_id) else 'disabled')
            forget.configure(state='normal' if saved else 'disabled')
            resume.configure(state='normal' if row['vault_digest'] and saved and row['state'] in ('needs_link', 'paused', 'error') else 'disabled')

        def act(operation):
            try:
                operation(download_id)
                update()
                self.refresh()
            except (DownloadError, ValueError, OSError) as exc:
                status.configure(text=diagnostic(exc, self.lang))

        def resume_saved():
            row = self.engine._get(download_id)
            if row['scheduled_at'] is not None and not messagebox.askyesno(
                'VietFetch', self.t('schedule_manual'), parent=window,
            ):
                return
            if row['mode'] == 'single' and row['downloaded'] and not messagebox.askyesno(
                'VietFetch', self.t('single_note'), parent=window,
            ):
                return
            act(self.engine.resume_from_vault)

        save = ttk.Button(buttons, text=self.t('source_save'), command=lambda: act(self.engine.remember_source))
        forget = ttk.Button(buttons, text=self.t('source_forget'), command=lambda: act(self.engine.forget_source))
        resume = ttk.Button(buttons, text=self.t('source_resume'), command=resume_saved)
        for button in (save, forget, resume):
            button.pack(side='left', padx=(0, 5))
        update()

    def hide_to_tray(self):
        if self.closing:
            return
        if self.tray_ready:
            self.root.withdraw()
            return
        if self.tray is not None:
            return
        try:
            self.tray = Tray(ASSETS/'icon-32.png', self.t('tray_show'), self.t('tray_quit'))
            self.tray_started = time.monotonic()
            self.tray.start()
        except (OSError, ImportError, RuntimeError, ValueError):
            self._tray_failed()

    def _show_from_tray(self):
        self.root.deiconify()
        self.root.lift()

    def _stop_tray(self):
        tray, self.tray = self.tray, None
        self.tray_ready = False
        if tray is not None:
            try:
                tray.stop()
            except (OSError, RuntimeError, ValueError):
                pass

    def _tray_failed(self):
        self._stop_tray()
        self._show_from_tray()
        messagebox.showerror('VietFetch', self.t('tray_error'), parent=self.root)

    def _poll_tray(self):
        if self.tray is None:
            return
        event = self.tray.next_event()
        if event == 'ready':
            try:
                self.tray.show_icon()
            except (OSError, RuntimeError, ValueError):
                self._tray_failed()
                return
            self.tray_ready = True
            self.root.withdraw()
        elif event == 'show':
            self._show_from_tray()
        elif event == 'quit':
            self.close()
        elif not self.tray_ready and time.monotonic() - self.tray_started > 4:
            self._tray_failed()

    def toggle_shutdown(self):
        if self.finish_plan:
            self.cancel_shutdown()
            return
        rows = self.engine.list()
        plan = FinishPlan(rows)
        if plan.check(rows, False) != 'wait':
            messagebox.showinfo(self.t('power_title'),self.t('power_block'),parent=self.root)
            return
        if messagebox.askyesno(self.t('power_title'), self.t('power_ask').format(n=len(plan.targets)),
                               parent=self.root, default='no'):
            self.finish_plan = plan
            self.power_button.configure(text=self.t('disarm'))

    def cancel_shutdown(self):
        self.finish_plan = None
        if self.power_window is not None:
            self.power_window.destroy()
            self.power_window = None
        self.power_button.configure(text=self.t('power'))

    def poll_shutdown(self):
        if not self.finish_plan:
            return
        with self.engine.lock:
            status = self.finish_plan.check(self.engine.list(), bool(self.engine.workers))
        if status == 'cancel':
            self.cancel_shutdown()
            self._show_from_tray()
            messagebox.showinfo(self.t('power_title'),self.t('power_cancel'),parent=self.root)
            return
        if status != 'ready':
            return
        now = time.monotonic()
        if self.power_window is None:
            if self.modal_open() or self.root.grab_current() is not None:
                return
            self._show_from_tray()
            w = self.power_window = self.dialog(self.t('power_title'),490,205)
            w.protocol('WM_DELETE_WINDOW', self.cancel_shutdown)
            w.bind('<Escape>', lambda e: self.cancel_shutdown())
            self.power_label = ttk.Label(w,wraplength=420,font=('TkDefaultFont',12,'bold'))
            self.power_label.pack(padx=20,pady=24)
            cancel = ttk.Button(w,text=self.t('disarm'),command=self.cancel_shutdown,style='Primary.TButton')
            cancel.pack()
            cancel.focus_set()
            w.lift()
            self.power_deadline = now + 60
            self.power_last = now
        if (now-self.power_last > 3 or not self.power_window.winfo_exists()
                or self.power_window.state() != 'normal' or self.root.grab_current() is not self.power_window):
            self.cancel_shutdown()
            return
        self.power_last = now
        remaining = self.power_deadline - now
        if remaining > 0:
            self.power_label.configure(text=self.t('power_timer').format(n=int(remaining+0.999)))
            return
        self.cancel_shutdown()
        try:
            request_shutdown()
        except (OSError, subprocess.SubprocessError, KeyError):
            messagebox.showerror(self.t('power_title'),self.t('power_fail'),parent=self.root)

    def poll(self):
        self.poll_after = None
        if self.closing: return
        self._poll_tray()
        if self.closing: return
        self.poll_shutdown()
        if self.closing:return
        self._poll_updates()
        events = self.engine.completed_events()
        if self.root.state() != 'withdrawn' or self.mini or events:
            self.refresh()
        done = [self.current[k] for k in events if k in self.current and self.current[k]['state']=='completed']
        if done:
            self.show_completed(done)
        setup = self.browser_window
        if self.bridge and (not self.modal_open() or (setup and self.root.grab_current() in (setup,getattr(setup,"install_guide",setup)))):
            url=self.bridge.take()
            if url is not None:
                if setup:
                    setup.destroy()
                self.root.deiconify(); self.root.lift()
                if isinstance(url, Capture): self.add_dialog(initial_url=url.url, capture=url)
                elif isinstance(url, VideoOffer):
                    self.add_dialog(initial_url=url.url,video_height=url.height)
                elif isinstance(url, list):
                    self.batch_dialog(url)
                else:
                    self.add_dialog(initial_url=url)
        self.poll_after = self.root.after(400, self.poll)
    def action(self,fn):
        if self.closing:return
        try: fn(); self.refresh()
        except (DownloadError,OSError,ValueError) as e: messagebox.showerror('VietFetch',diagnostic(e, self.lang),parent=self.root)
    def pause(self):
        if self.apply_selection("pause"): return
        if self.selected: self.action(lambda:self.engine.pause(self.selected))
    def resume(self, download_id=None, parent=None):
        if download_id is None and self.apply_selection("resume"): return
        download_id = download_id or self.selected
        if download_id not in self.current:return
        r=self.current[download_id]
        if r['state']=='needs_link': self.refresh_link(download_id, parent); return
        if video_recovery.can_review(self.engine, r):
            return video_recovery.review(self, r, parent)
        if r['scheduled_at'] is not None and not messagebox.askyesno('VietFetch',self.t('schedule_manual'),parent=parent or self.root):return
        if r['mode']=='single' and r['downloaded'] and not messagebox.askyesno('VietFetch',self.t('single_note'),parent=parent or self.root):return
        self.action(lambda:self.engine.resume(download_id))
    def refresh_link(self, download_id=None, parent=None):
        download_id = download_id or self.selected
        if download_id not in self.current:return
        r=self.current[download_id]
        if r['scheduled_at'] is not None and not messagebox.askyesno('VietFetch',self.t('schedule_manual'),parent=parent or self.root):return
        prompt=self.t('link_note') + ('\n\n'+self.t('single_note') if r['mode']=='single' and r['downloaded'] else '')
        url=simpledialog.askstring('VietFetch',prompt,parent=parent or self.root)
        if url: self.action(lambda:self.engine.resume(download_id,url))
    def _stop_bridge(self):
        if self.bridge is not None:
            bridge,self.bridge=self.bridge,None
            bridge.close()
    def _on_destroy(self, event):
        if event.widget is self.root:
            for callback in (self.poll_after, self.update_after):
                if callback is not None:
                    self.root.after_cancel(callback)
            self._stop_tray()
            self._stop_bridge()
    def browser_dialog(self,welcome=False):
        if self.closing:return
        w=self.dialog(self.t('browser'),720,610); w.minsize(720,610)
        self.browser_window = w
        def forget(event):
            if event.widget is w and self.browser_window is w:
                self.browser_window = None
        w.bind('<Destroy>',forget,add='+')
        f=ttk.Frame(w,padding=18); f.pack(fill='both',expand=True)
        vi=self.lang=='vi'
        heading=('Kết nối trình duyệt đầu tiên' if vi else 'Connect your first browser') if welcome else self.t('capture_title')
        ttk.Label(f,text=heading,style='Heading.TLabel').pack(anchor='w',pady=(0,6))
        if welcome:
            self.engine.browser_option('guide_rc4',True)
        bar=ttk.Frame(f,style='Panel.TFrame',padding=12); bar.pack(fill='x')
        status=ttk.Label(bar,style='Panel.TLabel',font=('TkDefaultFont',11,'bold'))
        status.pack(side='left')
        wake=tk.BooleanVar(w,value=self.engine.browser_option('browser_wake') or welcome)
        def save_wake():
            if wake.get() and not self.bridge:
                try:
                    self.bridge=BrowserBridge(self.engine.data_dir)
                except (OSError,ValueError):
                    wake.set(False)
                    status.configure(text=self.t('browser_failed'),foreground=self.c['danger'])
                    return
            if wake.get():
                self.engine.save_startup_options(self.engine.startup_options()[0],True)
            self.engine.browser_option('browser_wake',wake.get())
            update()
        ttk.Checkbutton(f,variable=wake,command=save_wake,
                        text='Tự mở VietFetch khi tiện ích gửi liên kết' if vi else 'Launch VietFetch when the extension sends a link').pack(anchor='w',pady=(6,8))
        def enable_and_remember():
            if not self.bridge:
                self.bridge=BrowserBridge(self.engine.data_dir)
            self.engine.save_startup_options(self.engine.startup_options()[0],True)
            self.engine.browser_option('browser_wake',wake.get())
            update()
        refresh_checks = browser_rows(self, f, enable_and_remember)
        steps = (('Chọn Kết nối cạnh trình duyệt bạn dùng. Làm theo hướng dẫn cài tiện ích.',
                  'Mở trang tiện ích bên trên. Bật chế độ nhà phát triển và tải thư mục đã giải nén. Với Firefox, nạp tạm manifest.json sau mỗi lần mở lại.',
                  'Bật Tự động bắt lượt tải trong tiện ích và cấp quyền. Tải lại trang YouTube để thấy nút Tải về.') if vi else
                 ('Choose Connect to register and see installation steps.',
                  'Enable developer mode and load unpacked. On Firefox load manifest.json as a temporary add-on after every restart.',
                  'Enable automatic capture in the extension and grant download permission. Reload YouTube to show the button.'))
        for i,k in enumerate(steps,1):
            line=ttk.Frame(f); line.pack(fill='x',pady=4)
            ttk.Label(line,text=str(i),width=3,foreground=self.c['primary'],font=('TkDefaultFont',11,'bold')).pack(side='left',anchor='n')
            ttk.Label(line,text=k,wraplength=630,justify='left').pack(side='left')
        def update():
            refresh_checks()
            status.configure(text=self.t('browser_on' if self.bridge else 'browser_off'),
                             foreground=self.c['primary' if self.bridge else 'muted'])
            action.configure(text=self.t('browser_disable' if self.bridge else 'browser_enable'))
        def toggle():
            try:
                if self.bridge:
                    self._stop_bridge()
                    wake.set(False)
                    self.engine.browser_option('browser_wake',False)
                    self.engine.save_startup_options(self.engine.startup_options()[0],False)
                else:self.bridge=BrowserBridge(self.engine.data_dir)
                update()
            except (OSError,ValueError):
                status.configure(text=self.t('browser_failed'),foreground=self.c['danger'],wraplength=300)
        row=ttk.Frame(f); row.pack(side='bottom',fill='x')
        ttk.Button(row,text=self.t('close'),command=w.destroy).pack(side='right')
        from .integration import diagnostics
        ttk.Button(row,text='Chẩn đoán kết nối' if vi else 'Diagnostics',
                   command=lambda:diagnostics(self,w)).pack(side='left')
        action=ttk.Button(bar,style='Primary.TButton',command=toggle); action.pack(side='right')
        update()
        return w
    def settings_dialog(self):
        if self.closing:return
        w=self.dialog(self.t('settings'),610,565); w.minsize(570,540)
        f=ttk.Frame(w,padding=20); f.pack(fill='both',expand=True)
        config=self.engine.settings(); cap=tk.StringVar(value=str(config['global_limit']//1024)); attempts=tk.StringVar(value=str(config['max_retries']))
        ttk.Label(f,text=self.t('settings_hint'),wraplength=475,style='Muted.TLabel').pack(anchor='w',pady=(0,12))
        for key,var in [('global_limit',cap),('retry_count',attempts)]:
            ttk.Label(f,text=self.t(key)).pack(anchor='w',pady=(6,3)); ttk.Entry(f,textvariable=var).pack(fill='x')
        restore, browser = self.engine.startup_options()
        try:
            registered = login.configure(self.engine.data_dir)
        except OSError:
            registered = None
        launch = tk.BooleanVar(value=bool(registered))
        recover = tk.BooleanVar(value=restore)
        handoff = tk.BooleanVar(value=browser)
        ttk.Separator(f).pack(fill='x',pady=8)
        ttk.Checkbutton(f,text=self.t('login'),variable=launch,
                        state='disabled' if registered is None else 'normal').pack(anchor='w')
        ttk.Checkbutton(f,text=self.t('restore'),variable=recover).pack(anchor='w')
        ttk.Checkbutton(f,text=self.t('bridge_start'),variable=handoff).pack(anchor='w')
        ttk.Label(f,text=self.t('startup_help'),style='Muted.TLabel',wraplength=520).pack(anchor='w',pady=5)
        buttons=ttk.Frame(f);buttons.pack(side='bottom',fill='x',pady=(8,0))
        error=ttk.Label(f,text='',wraplength=475,foreground=self.c['danger']);error.pack(anchor='w',pady=6)
        if registered is None: error.configure(text=self.t('login_error'))
        def submit():
            try:
                self.engine.configure(int(cap.get())*1024,int(attempts.get()))
                if registered is not None:
                    login.configure(self.engine.data_dir, launch.get())
                self.engine.save_startup_options(recover.get(),handoff.get())
                w.destroy()
                self.refresh()
            except OSError:
                error.configure(text=self.t('login_error'))
            except (ValueError,DownloadError) as e:error.config(text=diagnostic(e, self.lang))
        ttk.Button(buttons,text=self.t('save'),style='Primary.TButton',command=submit).pack(side='right');ttk.Button(buttons,text=self.t('cancel'),command=w.destroy).pack(side='right',padx=8)
    def queue_dialog(self, download_id=None):
        ids = (download_id,) if download_id else self.tree.selection()
        if self.closing or not ids: return
        rows = [self.current[key] for key in ids]
        many = len(rows) > 1
        w = self.dialog(self.t('queue_title'), 570, 480)
        w.minsize(530,460)
        f = ttk.Frame(w,padding=18)
        f.pack(fill='both',expand=True)
        title = self.t('selected_count').format(n=len(ids)) if many else rows[0]['name']
        ttk.Label(f,text=title,width=1,font=('TkDefaultFont',11,'bold')).pack(fill='x')
        ttk.Label(f,text=self.t('keep_fields' if many else 'queue_hint'),wraplength=475,
                  style='Muted.TLabel').pack(anchor='w',pady=(6,10))
        choices = [self.t(key) for key in ('low','normal','high')]
        group = ttk.Combobox(f,values=sorted({r['queue_name'] for r in self.current.values() if r['queue_name']}))
        group.set(rows[0]['queue_name'] if not many else '')
        priority = ttk.Combobox(f,values=choices,state='readonly')
        priority.current(rows[0]['priority']+1 if not many else 1)
        limit = ttk.Combobox(f,values=('0','128','256','512','1024','2048','5120'))
        limit.set(str(rows[0]['speed_limit']//1024) if not many else '0')
        flags = {}
        for key, widget in [('queue_name',group),('priority',priority),('limit',limit)]:
            flag = flags[key] = tk.BooleanVar(value=not many)
            if many:
                mode = 'readonly' if widget is priority else 'normal'
                widget.configure(state='disabled')
                def toggle(field=widget, enabled=flag, state=mode):
                    field.configure(state=state if enabled.get() else 'disabled')
                ttk.Checkbutton(f,text=self.t(key),variable=flag,command=toggle).pack(anchor='w')
            else:
                ttk.Label(f,text=self.t(key)).pack(anchor='w')
            widget.pack(fill='x',pady=(3,10))
        error = ttk.Label(f,foreground=self.c['danger'],wraplength=470)
        error.pack(anchor='w')
        def submit():
            try:
                if not any(v.get() for v in flags.values()):
                    error.configure(text=self.t('keep_fields'))
                    return
                self.engine.edit_queue(ids, queue_name=group.get() if flags['queue_name'].get() else None,
                    priority=priority.current()-1 if flags['priority'].get() else None,
                    speed_limit=int(limit.get())*1024 if flags['limit'].get() else None)
                w.destroy()
                self.refresh()
            except (DownloadError,ValueError,OSError) as exc:
                error.configure(text=diagnostic(exc,self.lang))
        buttons = ttk.Frame(f)
        buttons.pack(side='bottom',fill='x')
        ttk.Button(buttons,text=self.t('save'),style='Primary.TButton',command=submit).pack(side='right')
        ttk.Button(buttons,text=self.t('cancel'),command=w.destroy).pack(side='right',padx=8)

    def schedule_dialog(self):
        if not self.selected or self.closing: return
        selected = set(self.tree.selection())
        ids = tuple(key for key in self.tree.get_children() if key in selected)
        if not ids: return
        many = len(ids) > 1
        id = ids[0]
        r = self.current[id]
        needs_url=not self.engine.has_source(id)
        single_warning=any(self.current[k]['mode']=='single' and self.current[k]['downloaded'] for k in ids)
        if many: needs_url=False
        height=485 + (80 if needs_url else 0) + (45 if single_warning else 0) + (120 if many else 0)
        w=self.dialog(self.t('schedule_title'),660,height); w.minsize(640,height)
        f=ttk.Frame(w,padding=20); f.pack(fill='both',expand=True)
        title=self.t('selected_count').format(n=len(ids)) if many else r['name']
        ttk.Label(f,text=title,width=1,font=('TkDefaultFont',12,'bold')).pack(fill='x',pady=(0,8))
        ttk.Label(f,text=self.t('schedule_hint'),wraplength=570).pack(anchor='w',pady=(0,8))
        repeat_row = ttk.Frame(f)
        repeat_row.pack(fill='x')
        ttk.Label(repeat_row,text=self.t('repeat')).pack(side='left')
        frequency = ttk.Combobox(repeat_row, state='readonly', width=15,
                                 values=[self.t(k) for k in ('once','daily','weekly')])
        frequency.current((0,1,7).index(r['repeat_days']) if not many else 0)
        frequency.pack(side='left',padx=8)
        ttk.Label(repeat_row,text=datetime.now().astimezone().strftime('%Z %z'),style='Muted.TLabel').pack(side='right')
        vals={}
        for key,value in [('schedule_start',format_time(r['scheduled_at']) or suggested_start()),('schedule_stop',format_time(r['stop_at']))]:
            ttk.Label(f,text=self.t(key)).pack(anchor='w',pady=(8,2)); vals[key]=tk.StringVar(value=value); ttk.Entry(f,textvariable=vals[key]).pack(fill='x')
        presets=ttk.Frame(f)
        presets.pack(fill='x',pady=5)
        for minutes in (5,15,30,60):
            ttk.Button(presets,text=f"+{minutes} {self.t('minutes')}",
                       command=lambda m=minutes: vals['schedule_start'].set(format_time(time.time()+60*m))).pack(side='left',padx=2)
        gap = tk.StringVar(value='0')
        if many:
            row=ttk.Frame(f)
            row.pack(fill='x',pady=4)
            ttk.Label(row,text=self.t('gap')).pack(side='left')
            ttk.Spinbox(row,from_=0,to=1440,textvariable=gap,width=6).pack(side='left',padx=8)
            ttk.Label(f,text=self.t('bulk_time'),wraplength=570,style='Muted.TLabel').pack(anchor='w')
            last = ttk.Label(f)
            last.pack(anchor='w',pady=(4,0))
            def preview_last(*args):
                try:
                    minutes = int(gap.get())
                    if not 0 <= minutes <= 1440: raise ValueError()
                    when = parse_time(vals['schedule_start'].get()) + (len(ids)-1)*minutes*60
                    last.configure(text=f"#{len(ids)}   ·   {format_time(when)}")
                except (ValueError, OverflowError, OSError):
                    last.configure(text='—')
            gap.trace_add('write', preview_last)
            vals['schedule_start'].trace_add('write', preview_last)
            preview_last()
        if needs_url:
            ttk.Label(f,text=self.t('schedule_link'),wraplength=570).pack(anchor='w',pady=(8,2)); vals['url']=tk.StringVar(); ttk.Entry(f,textvariable=vals['url']).pack(fill='x')
        if single_warning:
            ttk.Label(f,text=self.t('single_note'),style='Muted.TLabel',wraplength=570).pack(anchor='w',pady=(5,0))
        ttk.Label(f,text=self.t('schedule_verifying'),style='Muted.TLabel',wraplength=570).pack(anchor='w',pady=8)
        error=ttk.Label(f,text='',foreground=self.c['danger'],wraplength=570); error.pack(anchor='w')
        def submit():
            try:
                start=parse_time(vals['schedule_start'].get()); stop_text=vals['schedule_stop'].get().strip(); end=parse_time(stop_text) if stop_text else None
                if many and any(not self.engine.has_source(key) for key in ids):
                    error.configure(text=self.t('missing_urls'))
                    return
                self.engine.schedule_many(ids,start,end,gap_minutes=int(gap.get()),repeat_days=(0,1,7)[frequency.current()],
                                          new_url=vals['url'].get() if needs_url else None)
                w.destroy(); self.filter='scheduled'; self.refresh()
            except (DownloadError,ValueError,OSError,OverflowError) as e: error.config(text=diagnostic(e, self.lang))
        buttons=ttk.Frame(f); buttons.pack(side='bottom',fill='x',pady=(6,0))
        ttk.Button(buttons,text=self.t('schedule_save'),style='Primary.TButton',command=submit).pack(side='right')
        ttk.Button(buttons,text=self.t('cancel'),command=w.destroy).pack(side='right',padx=8)
        if all(self.current[key]['scheduled_at'] is not None for key in ids):
            def cancel_schedule():
                try:
                    self.engine.cancel_schedules(ids); w.destroy(); self.clear_filters()
                except (DownloadError,OSError,ValueError) as e: error.config(text=diagnostic(e, self.lang))
            ttk.Button(buttons,text=self.t('schedule_cancel'),command=cancel_schedule).pack(side='left')

    def remove(self):
        if self.selected and messagebox.askyesno('VietFetch',self.t('remove_note'),parent=self.root): self.action(lambda:self.engine.remove(self.selected))
    def show_folder(self, download_id=None):
        download_id = download_id or self.selected
        if download_id not in self.current:return
        path=Path(self.current[download_id]['target']).parent
        def open_dir():
            if sys.platform=='win32': os.startfile(str(path))
            else: subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(path)])
        self.action(open_dir)
    def dialog(self,title,width=620,height=430):
        win=tk.Toplevel(self.root); win.title(title); self.root.update_idletasks()
        x=self.root.winfo_rootx()+max(0,(self.root.winfo_width()-width)//2); y=self.root.winfo_rooty()+max(0,(self.root.winfo_height()-height)//2)
        win.geometry(f'{width}x{height}{x:+d}{y:+d}'); win.configure(bg=self.c['bg']); win.transient(self.root); win.grab_set(); return win
    def add_dialog(self,initial_url=None,capture=None,video_height=0):
        if self.closing:return
        title = self.t('browser_review') if initial_url else self.t('new')
        w=self.dialog(title,710,635 if capture else 575)
        w.minsize(680,590 if capture else 530)
        f=ttk.Frame(w,padding=(20,12))
        f.pack(fill='both',expand=True)
        header = ttk.Frame(f,style='Panel.TFrame',padding=(14,10))
        header.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,4))
        ttk.Label(header,text=title,style='Panel.TLabel',font=('TkDefaultFont',14,'bold')).pack(anchor='w')
        preview = ttk.Label(header,style='Panel.TLabel',foreground=self.c['primary'],width=1)
        preview.pack(fill='x',pady=(4,0))
        vals={k:tk.StringVar(value=v) for k,v in [('url',initial_url or ''),('destination',''),('checksum',''),('connections','4'),('limit','0')]}
        for i,k in enumerate(vals):
            if i<3:
                ttk.Label(f,text=self.t(k)).grid(row=i*2+1,column=0,columnspan=2,sticky='w',pady=(6,2))
                ent=ttk.Entry(f,textvariable=vals[k])
                ent.grid(row=i*2+2,column=0,columnspan=2 if i==2 else 1,sticky='ew',padx=(0,8))
            else:
                if i==3:
                    options=ttk.Frame(f)
                    options.grid(row=7,column=0,columnspan=2,sticky='ew',pady=(8,3))
                    options.columnconfigure(0,weight=1)
                    options.columnconfigure(1,weight=2)
                ttk.Label(options,text=self.t(k)).grid(row=0,column=i-3,sticky='w')
                ent=ttk.Entry(options,textvariable=vals[k],width=10)
                ent.grid(row=1,column=i-3,sticky='ew',padx=(0,8),pady=3)
            if k=='url':
                ent.focus_set()
                if capture: ent.configure(state='readonly')
                if not initial_url:
                    def paste():
                        try:
                            vals['url'].set(validate_url(w.clipboard_get().strip()))
                        except (tk.TclError, DownloadError, ValueError):
                            error.configure(text=self.t('bad_clipboard'))
                    ttk.Button(f,text=self.t('paste'),command=paste).grid(row=2,column=1)
            if k=='destination':
                destination_entry = ent
                ent.bind('<Map>',lambda event: event.widget.xview_moveto(1))
                def browse():
                    try: name=suggested_name(validate_url(vals['url'].get()))
                    except DownloadError: name='download'
                    path=filedialog.asksaveasfilename(parent=w,initialfile=name,initialdir=str(Path.home()/'Downloads'))
                    if path:
                        vals['destination'].set(path)
                        destination_entry.xview_moveto(1)
                ttk.Button(f,text=self.t('browse'),command=browse).grid(row=4,column=1)
        f.columnconfigure(0,weight=1)
        error=ttk.Label(f,text=self.t('browser_confirm_hint') if initial_url else '',foreground=self.c['danger'],wraplength=600); error.grid(row=10,column=0,columnspan=2,sticky='w',pady=(8,0))
        if capture:
            timer = None
            def countdown():
                nonlocal timer
                timer = None
                if not capture.pending():
                    w.destroy()
                    return
                remaining = max(1,int(capture.deadline-time.monotonic()+.99))
                timer_bar.configure(value=remaining)
                self_hint.configure(text=self.t('captured').format(n=remaining),
                                    foreground=self.c['danger' if remaining <= 10 else 'primary'])
                timer = w.after(300,countdown)
            def end_review(event):
                if event.widget is w:
                    if timer is not None: w.after_cancel(timer)
                    capture.decline()
            w.bind('<Destroy>',end_review,add='+')
            notice = ttk.Frame(f,style='Panel.TFrame',padding=(10,7))
            notice.grid(row=11,column=0,columnspan=2,sticky='ew')
            self_hint = ttk.Label(notice,wraplength=590,style='Panel.TLabel')
            self_hint.pack(anchor='w')
            timer_bar = ttk.Progressbar(notice,maximum=90)
            timer_bar.pack(fill='x',pady=(5,0))
            error.configure(text='')
            countdown()
            if not capture.pending(): return
        rules = self.engine.folder_rules()
        balance = tk.BooleanVar(value=False)
        balance_box=ttk.Checkbutton(f,text=self.t('balance'),variable=balance,style='Column.TCheckbutton')
        balance_box.grid(row=12,column=0,columnspan=2,sticky='w',pady=6)
        from .quality_view import Quality
        quality=w.quality=Quality(self,f,vals['url'],options,balance_box,lambda title: suggest(video_title=title))
        if video_height and quality.key and video_height in quality.values:
            quality.choices.current(quality.values.index(video_height))
        allow = tk.BooleanVar(value=False)
        duplicate = ttk.Checkbutton(f,text=self.t('allow_copy'),variable=allow,style='Column.TCheckbutton')
        def recover_existing():
            url=vals['url'].get()
            w.destroy()
            self.relink_dialog(initial=url)
        recover=w.recover=ttk.Button(f,text='Khôi phục lượt cũ' if self.lang=='vi' else 'Restore existing',
                                    command=recover_existing)
        def warn(*args):
            allow.set(False)
            duplicate.grid_remove()
            recover.grid_remove()
            error.configure(text=self.t('browser_confirm_hint') if initial_url and not capture else '')
            try:
                found = self.engine.duplicate(vals['url'].get())
            except (DownloadError,ValueError):
                return
            if found:
                error.configure(text=f"{self.t('duplicate')} · {found['name'][:44]} ({self.status(found['state'])})")
                duplicate.grid(row=13,column=0,columnspan=2,sticky='w')
                if not capture and found['state']=='needs_link':
                    recover.grid(row=13,column=0,columnspan=2,sticky='e')
        vals['url'].trace_add('write',warn)
        warn()
        root = Path.home() / 'Downloads'
        reserved = {row['target'].casefold() for row in self.current.values()}
        automatic = [None]
        def suggest(*args,video_title=None):
            if vals['destination'].get() not in ('', automatic[0]):
                return
            try:
                url = validate_url(vals['url'].get())
                name = (video.title_name(video_title,video.video_id(url)) if video_title and video.video_id(url)
                        else suggested_name(url))
                if capture and capture.name:
                    from urllib.parse import quote
                    name = suggested_name('https://local/' + quote(capture.name, safe=''))
                path = available_path(category_dir(root, name, url=url, rules=rules), name, reserved)
                automatic[0] = str(path)
            except (DownloadError, ValueError, OSError):
                automatic[0] = ''
            vals['destination'].set(automatic[0])
            destination_entry.xview_moveto(1)
        def describe(*args):
            path = Path(vals['destination'].get())
            if not path.name:
                preview.configure(text='Dán liên kết để gợi ý tên tệp và thư mục lưu.' if self.lang=='vi'
                                  else 'Paste a link to suggest a filename and folder.')
                return
            name = path.name
            if len(name)>45:
                name = name[:28]+'…'+name[-14:]
            try:
                is_video = video.video_id(vals['url'].get())
            except ValueError:
                is_video = False
            if is_video:
                preview.configure(text='YouTube  ·  MP4 có âm thanh  ·  Chỉ tải video bạn được phép lưu.' if self.lang=='vi'
                                  else 'YouTube  ·  MP4 with audio  ·  Only save videos you have permission to download.')
                return
            preview.configure(text=f"{self.t(category_for(path.name))}   ·   {name}   ·   {path.parent.name[:22]}")
        vals['destination'].trace_add('write', describe)
        def changed_source(*args):
            suggest()
            describe()
        vals['url'].trace_add('write',changed_source)
        suggest()
        def submit(start):
            try:
                url=validate_url(vals['url'].get()); dest=vals['destination'].get()
                if start and quality.key and quality.lookup is not None:
                    quality.hint.configure(text='Vui lòng chờ kết quả kiểm tra video.' if self.lang=='vi'
                                          else 'Please wait for the video check to finish.')
                    return
                if start and quality.key and quality.blocker:
                    quality.show_blocker()
                    return
                if not dest: raise DownloadError('Destination is required.')
                if video.video_id(url)=='':
                    raise DownloadError(video.INVALID)
                if video.video_id(url) and not dest.lower().endswith('.mp4'):
                    raise DownloadError('Select an MP4 destination for YouTube.')
                connections, limit = int(vals['connections'].get()), int(vals['limit'].get())*1024
                if not allow.get() and self.engine.duplicate(url):
                    warn()
                    return
                if dest == automatic[0]:
                    root.mkdir(exist_ok=True)
                    if category_dir(root, Path(dest).name, create=True, url=url, rules=rules) != Path(dest).parent:
                        raise DownloadError('Choose an existing destination folder.')
                def add():
                    return self.engine.add(url,dest,connections,vals['checksum'].get(),limit,start=start,balance=balance.get(),video_height=quality.height)
                id = capture.commit(add) if capture else add()
                if id is None:
                    w.destroy()
                    return
                self.selected=id; w.destroy(); self.clear_filters(); self.tree.see(id)
                if start: self.open_monitor(id)
            except (DownloadError,ValueError,OSError) as e: error.config(text=diagnostic(e, self.lang))
        f.rowconfigure(14,weight=1)
        buttons=ttk.Frame(f)
        buttons.grid(row=15,column=0,columnspan=2,sticky='e',pady=(5,0))
        ttk.Button(buttons,text=self.t('in_browser' if capture else 'cancel'),command=w.destroy).pack(side='left',padx=3); ttk.Button(buttons,text=self.t('queue'),command=lambda:submit(False)).pack(side='left',padx=3)
        quality.start=ttk.Button(buttons,text=self.t('start'),style='Primary.TButton',command=lambda:submit(True))
        quality.start.pack(side='left',padx=3)
        quality.controls()
        w.bind('<Escape>',lambda _: w.destroy())
        return w
    def batch_dialog(self, browser_urls=None):
        if self.closing:return
        w=self.dialog(self.t('batch'),740,600); w.minsize(650,570); f=ttk.Frame(w,padding=18); f.pack(fill='both',expand=True)
        ttk.Label(f,text=self.t('review_many' if browser_urls else 'batch_hint'),wraplength=675).pack(anchor='w',pady=(0,8)); urls=tk.Text(f,height=6,wrap='none',bg=self.c['panel'],fg=self.c['text'],insertbackground=self.c['text']); urls.pack(fill='x')
        if browser_urls:
            urls.insert('1.0', '\n'.join(browser_urls))
        folder=tk.StringVar(value=str(Path.home()/'Downloads')); row=ttk.Frame(f); row.pack(fill='x',pady=8); ttk.Entry(row,textvariable=folder).pack(side='left',fill='x',expand=True)
        def pick():
            path=filedialog.askdirectory(parent=w)
            if path:folder.set(path)
        ttk.Button(row,text=self.t('browse'),command=pick).pack(side='right',padx=(7,0))
        rules = self.engine.folder_rules()
        skip = tk.BooleanVar(value=True)
        ttk.Checkbutton(f,text=self.t('skip_dupes'),variable=skip).pack(anchor='w')
        organize = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text=self.t('organize'), variable=organize).pack(anchor='w', pady=4)
        preview=tk.Listbox(f,height=10,bg=self.c['panel'],fg=self.c['text']); preview.pack(fill='both',expand=True); error=ttk.Label(f,text='',wraplength=680); error.pack(anchor='w',pady=5)
        jobs=[]; snapshot=None
        def show():
            nonlocal snapshot,jobs
            try:
                snapshot=(urls.get('1.0','end-1c'),folder.get(),organize.get(),skip.get())
                skipped = set()
                def already_added(url):
                    if skip.get() and self.engine.duplicate(url):
                        skipped.add(url)
                        return True
                    return False
                jobs=preview_batch(*snapshot[:2],[r['target'] for r in self.engine.list()], organized=snapshot[2],literal=bool(browser_urls),rules=rules,skip=already_added)
                preview.delete(0,'end')
                for _,p in jobs:preview.insert('end',str(p.relative_to(Path(folder.get()).expanduser().resolve())))
                summary = self.t('skipped_urls').format(n=len(skipped)) if skipped else folder.get()
                error.config(text=f"{len(jobs)} {self.t('files')} · {summary}")
                confirm.configure(state='normal' if jobs else 'disabled')
            except (DownloadError,OSError,ValueError) as e: jobs=[]; preview.delete(0,'end'); error.config(text=diagnostic(e, self.lang)); confirm.configure(state='disabled')
        def submit():
            if snapshot!=(urls.get('1.0','end-1c'),folder.get(),organize.get(),skip.get()): show(); error.config(text=self.t('updated'));return
            if skip.get() and any(self.engine.duplicate(url) for url,p in jobs):
                show()
                return
            added=0
            try:
                for url,p in jobs:
                    if organize.get():
                        if category_dir(folder.get(), suggested_name(url), create=True, url=url, rules=rules) != p.parent:
                            raise DownloadError('Choose an existing destination folder.')
                    self.engine.add(url,p)
                    added+=1
            except (DownloadError,OSError,ValueError) as e:messagebox.showerror('VietFetch',self.t('added').format(count=added,total=len(jobs))+' '+diagnostic(e, self.lang),parent=w)
            w.destroy(); self.clear_filters()
        buttons=ttk.Frame(f);buttons.pack(fill='x',pady=(5,0));ttk.Button(buttons,text=self.t('preview'),command=show).pack(side='left');confirm=ttk.Button(buttons,text=self.t('confirm'),style='Primary.TButton',state='disabled',command=submit);confirm.pack(side='right');ttk.Button(buttons,text=self.t('cancel'),command=w.destroy).pack(side='right',padx=8)
        if browser_urls: show()

    def close(self):
        if self.closing:return
        self.closing=True
        self.cancel_shutdown()
        self._stop_tray()
        self._stop_bridge()
        for w in self.root.winfo_children():
            if isinstance(w,tk.Toplevel): w.destroy()
        self.footer.config(text=self.t('closing'))
        done=threading.Event()
        def shutdown():
            try:self.engine.close()
            finally:done.set()
        threading.Thread(target=shutdown,daemon=False).start()
        def check():
            if done.is_set():self.root.destroy()
            else:self.root.after(100,check)
        check()

def main():
    parser=argparse.ArgumentParser(prog='VietFetch'); parser.add_argument('--browser-wake',action='store_true',help=argparse.SUPPRESS); parser.add_argument('--data-dir',type=Path,default=app_data()); parser.add_argument('--lang',choices=('vi','en')); parser.add_argument('--theme',choices=('light','dark')); parser.add_argument('--smoke-test',type=Path,help='Kiểm tra giao diện trong môi trường riêng và tạo báo cáo JSON mới.'); args=parser.parse_args()
    if args.smoke_test is not None:
        from .smoke import run
        return run(args.smoke_test)
    if args.browser_wake:
        from .wake import enabled
        if not enabled(args.data_dir):
            return 1
    root=tk.Tk()
    if args.browser_wake:
        root.withdraw()
    try:engine=Engine(args.data_dir)
    except (DownloadError,OSError) as e:
        if not args.browser_wake:
            messagebox.showerror('VietFetch',diagnostic(e,args.lang or 'vi'),parent=root)
        root.destroy()
        return 1
    lang, theme = engine.appearance()
    app=App(root,engine,args.lang or lang,args.theme or theme)
    if args.browser_wake:
        root.deiconify()
    elif getattr(sys,'frozen',False) and not engine.browser_option('guide_rc4'):
        root.after_idle(lambda:app.browser_dialog(welcome=True) if not app.modal_open() else None)
    root.mainloop()
    return 0
