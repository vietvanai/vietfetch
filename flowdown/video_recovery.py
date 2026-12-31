"""Recheck an existing video task without exposing the source or creating a copy."""
import sys
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser

from . import video, __version__
from .engine import DownloadError
from .messages import diagnostic
from .quality_view import Quality


# Code, Vietnamese title and English title. Never copy a raw extractor exception.
REASONS = {
    video.SIGN_IN: ('sign_in', 'YouTube yêu cầu xác minh', 'YouTube requires verification'),
    video.PRIVATE: ('private', 'Video giới hạn người xem', 'Restricted video'),
    video.PROTECTED: ('protected', 'Video được bảo vệ', 'Protected video'),
    video.REFUSED: ('refused', 'Máy chủ từ chối tải', 'Download declined'),
    video.LIVE: ('live', 'Chưa có bản ghi', 'Recording unavailable'),
    video.GONE: ('gone', 'Video không còn khả dụng', 'Video unavailable'),
    video.LIMIT: ('limit', 'Chưa có mức chất lượng phù hợp', 'No matching quality'),
    video.UNAVAILABLE: ('no_formats', 'Chưa có MP4 kèm âm thanh', 'No MP4 with audio'),
    video.NETWORK: ('network', 'Kết nối bị gián đoạn', 'Connection interrupted'),
    video.MISSING: ('missing', 'Thiếu thành phần video', 'Video component missing'),
    video.MERGE_FAILED: ('merge_failed', 'Chưa ghép được hình và tiếng', 'Merge failed'),
    video.VERIFY: ('invalid_media', 'Tệp chưa đạt kiểm tra hình và tiếng', 'Media check failed'),
}


def reason(row):
    if not row or row.get('state') != 'error' or row.get('mode') == 'ranged':
        return None
    error = (row.get('error') or '').removesuffix(' Retry budget exhausted or server requested a long delay.')
    return error if error in REASONS else None


def can_review(engine, row):
    return bool(reason(row) and engine.video_key(row['id']))


def summary(row):
    """Only fixed labels, allowlisted codes, and numeric metrics go to clipboard."""
    entry = REASONS.get(reason(row))
    height = row.get('video_height')
    limit = str(height) + 'p' if type(height) is int and height in video.HEIGHTS else 'auto'
    size = row.get('downloaded')
    count = size if type(size) is int and size >= 0 else 0
    platform = {'darwin': 'macOS', 'win32': 'Windows', 'linux': 'Linux'}.get(sys.platform, 'other')
    code = entry[0] if entry else 'unknown'
    return f'VietFetch {__version__} RC10 · {platform}\nYouTube · {code} · {limit} · {count} B'


class RecoveryCard(ttk.Frame):
    def __init__(self, parent, app, download_id):
        super().__init__(parent, style='Panel.TFrame', padding=(18, 14))
        self.app, self.download_id = app, download_id
        vi = self.vi = app.lang == 'vi'
        self.code = ttk.Label(self, style='Panel.TLabel', foreground=app.c['primary'],
                              font=('TkDefaultFont', 10, 'bold'))
        self.code.pack(anchor='w')
        self.title = ttk.Label(self, style='Panel.TLabel', font=('TkDefaultFont', 14, 'bold'),
                               wraplength=495, justify='left')
        self.title.pack(anchor='w', pady=(6, 5))
        self.advice = ttk.Label(self, style='Panel.TLabel', wraplength=490, justify='left')
        self.advice.pack(anchor='w')
        actions = ttk.Frame(self, style='Panel.TFrame')
        actions.pack(anchor='w', pady=(12, 6))
        self.open = ttk.Button(actions, text='Mở YouTube' if vi else 'Open YouTube', command=self.open_site)
        self.open.pack(side='left')
        self.copy = ttk.Button(actions, text='Chép chẩn đoán' if vi else 'Copy diagnostics', command=self.copy_info)
        self.copy.pack(side='left', padx=8)
        self.feedback = ttk.Label(self, style='Panel.TLabel', foreground=app.c['muted'], wraplength=490)
        self.feedback.pack(anchor='w')

    def open_site(self):
        key = self.app.engine.video_key(self.download_id)
        if key:
            webbrowser.open_new_tab('https://www.youtube.com/watch?v=' + key)

    def copy_info(self):
        row = self.app.current.get(self.download_id)
        if not can_review(self.app.engine, row):
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(summary(row))
        except tk.TclError:
            self.feedback.configure(text='Chưa chép được. Hãy thử lại.' if self.vi else 'Clipboard unavailable.')
        else:
            self.feedback.configure(text='Đã chép chẩn đoán, không kèm liên kết hoặc tên tệp.' if self.vi
                                    else 'Diagnostics copied without the link or file name.')

    def show(self, row):
        why = reason(row)
        code, title, english = REASONS[why]
        self.title.configure(text=title if self.vi else english)
        limit = row['video_height']
        label = f'{limit}p' if limit else ('Tự động' if self.vi else 'Auto')
        self.code.configure(text='YouTube   /   MP4   ·   ' + label)
        advice = diagnostic(why, self.app.lang)
        if why == video.SIGN_IN:
            advice = ('Mở YouTube và dùng tùy chọn tải chính thức nếu có. VietFetch không sử dụng phiên đăng nhập của trình duyệt.'
                      if self.vi else 'Open YouTube and use its official download option if available. VietFetch does not use your browser session.')
        elif why == video.LIMIT:
            advice = ('Kiểm tra lại để so sánh các mức có sẵn rồi đổi chất lượng cho lượt tải này.'
                      if self.vi else 'Check again to compare available resolutions and adjust this download.')
        elif why == video.NETWORK:
            advice = ('Kiểm tra kết nối mạng rồi kiểm tra lại nguồn video trước khi tải tiếp.'
                      if self.vi else 'Check your connection, then recheck the video before retrying.')
        self.advice.configure(text=advice)
        self.feedback.configure(text=('Mã chẩn đoán · ' if self.vi else 'Diagnostic code · ') + code)


def review(app, row, parent=None):
    """Ask for new public metadata. Only a separate confirmation may restart the job."""
    task, revision = row['id'], row['updated']
    key = app.engine.video_key(task)
    if not key or not reason(row):
        return
    vi = app.lang == 'vi'
    win = app.dialog('Kiểm tra lại video' if vi else 'Recheck video', 700, 416)
    win.minsize(670, 396)
    if parent is not None:
        win.transient(parent)
    body = ttk.Frame(win, padding=20)
    body.pack(fill='both', expand=True)
    body.columnconfigure(0, weight=1)
    body.rowconfigure(9, weight=1)
    ttk.Label(body, text='Tải lại cùng tệp' if vi else 'Retry the same file',
              font=('TkDefaultFont', 15, 'bold')).grid(row=0, column=0, sticky='w')
    ttk.Label(body, text=row['name'], width=1, style='Muted.TLabel').grid(row=1, column=0, sticky='ew', pady=(4, 9))
    ttk.Label(body, text='Giữ nguyên thư mục, hàng đợi và giới hạn tốc độ.' if vi else
              'The folder, queue and speed limit stay unchanged.').grid(row=2, column=0, sticky='w')
    source = tk.StringVar(master=win, value='https://www.youtube.com/watch?v=' + key)
    quality = win.quality = Quality(app, body, source, ttk.Frame(body), ttk.Frame(body), lambda title: None)
    quality.require_check = True
    if row['video_height'] in quality.values:
        quality.choices.current(quality.values.index(row['video_height']))
    status = ttk.Label(body, style='Muted.TLabel', wraplength=605, justify='left',
                       text='Kiểm tra chỉ đọc thông tin công khai. Bấm Tải lại để bắt đầu từ đầu.' if vi
                       else 'Checking only reads public information. Retry starts the file from the beginning.')
    status.grid(row=8, column=0, sticky='w', pady=(5, 0))
    footer = ttk.Frame(body)
    footer.grid(row=10, column=0, sticky='ew', pady=(8, 0))

    def submit():
        if app.closing or quality.lookup is not None or not quality.info or quality.blocker or quality.key != key:
            return
        if row['scheduled_at'] is not None and not messagebox.askyesno(
                'VietFetch', app.t('schedule_manual'), parent=win):
            return
        if row['downloaded'] and not messagebox.askyesno('VietFetch', app.t('single_note'), parent=win):
            return
        try:
            app.engine.resume(task, checked_video=(key, revision, quality.height))
        except (DownloadError, OSError, ValueError) as exc:
            status.configure(text=diagnostic(exc, app.lang), foreground=app.c['danger'])
            return
        win.destroy()
        app.refresh()
        app.open_monitor(task)

    quality.start = ttk.Button(footer, text='Tải lại' if vi else 'Retry', style='Primary.TButton', command=submit)
    quality.start.pack(side='right')
    ttk.Button(footer, text='Đóng' if vi else 'Close', command=win.destroy).pack(side='right', padx=8)
    win.bind('<Escape>', lambda _: win.destroy())
    quality.controls()
    quality.probe()
    return win
