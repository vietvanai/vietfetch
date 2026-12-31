"""Review links offline before reattaching them to unfinished tasks."""
import tkinter as tk
from tkinter import ttk
import sqlite3

from . import relink
from .engine import DownloadError
from .messages import diagnostic


def open_relink(app, human, *, scope=None, initial=''):
    if app.closing:
        return
    vi = app.lang == 'vi'
    def tr(v, e):
        return v if vi else e
    scope = None if scope is None else tuple(scope)
    win = app.dialog(tr('Khôi phục liên kết', 'Restore links'), 792, 552)
    win.minsize(720, 500)
    frame = ttk.Frame(win, padding=(22,18))
    frame.pack(fill='both', expand=True)
    head = ttk.Frame(frame)
    head.pack(fill='x')
    title = ttk.Label(head, font=('TkDefaultFont', 15, 'bold'))
    title.pack(side='left')
    step = ttk.Label(head, foreground=app.c['primary'], font=('TkDefaultFont',10,'bold'))
    step.pack(side='right')
    sub = ttk.Label(frame, style='Muted.TLabel', wraplength=665, justify='left')
    sub.pack(anchor='w', pady=(6,12))
    actions = ttk.Frame(frame)
    actions.pack(side='bottom', fill='x', pady=(12,0))
    primary = win.primary = ttk.Button(actions, style='Primary.TButton')
    primary.pack(side='right')
    back = win.back = ttk.Button(actions)
    back.pack(side='right', padx=8)
    note = ttk.Label(frame, justify='left', wraplength=665)
    note.pack(side='bottom', fill='x', pady=(10,0))
    edit = ttk.Frame(frame, style='Panel.TFrame', padding=14)
    ttk.Label(edit, text=tr('Liên kết gốc', 'Original links'), style='Panel.TLabel',
              font=('TkDefaultFont',10,'bold')).pack(anchor='w', pady=(0,8))
    area = ttk.Frame(edit)
    area.pack(fill='both', expand=True)
    links = win.links = tk.Text(area, wrap='none', height=6, width=35, undo=False, exportselection=False,
                                bg=app.c['bg'], fg=app.c['text'], insertbackground=app.c['text'],
                                highlightcolor=app.c['primary'], highlightbackground=app.c['line'],
                                highlightthickness=1, relief='flat', padx=10, pady=10, spacing3=5,
                                font=('TkDefaultFont',10))
    vertical = ttk.Scrollbar(area, command=links.yview)
    horiz = ttk.Scrollbar(area, orient='horizontal', command=links.xview)
    links.configure(yscrollcommand=vertical.set, xscrollcommand=horiz.set)
    vertical.pack(side='right',fill='y')
    horiz.pack(side='bottom',fill='x')
    links.pack(fill='both', expand=True)
    strip = ttk.Frame(edit, style='Panel.TFrame')
    strip.pack(fill='x', pady=(10,0))
    def paste():
        try:
            value = win.clipboard_get().strip()
        except tk.TclError:
            value = ''
        if value:
            links.insert('end', ('\n' if links.get('1.0','end-1c').strip() else '') + value)
            links.see('end')
            links.focus_set()
        else:
            note.configure(text=tr('Bảng tạm chưa có văn bản.', 'Clipboard has no text.'), foreground=app.c['danger'])
    ttk.Button(strip, text=tr('Dán liên kết','Paste links'), command=paste).pack(side='left')
    ttk.Button(strip, text=tr('Xóa nội dung','Clear'), command=lambda:links.delete('1.0','end')).pack(side='left',padx=6)
    ttk.Label(strip, text=tr('Tối đa 100 dòng','Up to 100 lines'),style='Panel.TLabel').pack(side='right')
    review = ttk.Frame(frame)
    counts = ttk.Label(review, foreground=app.c['primary'],font=('TkDefaultFont',10,'bold'))
    counts.pack(anchor='w',pady=(0,8))
    box = ttk.Frame(review)
    box.pack(fill='both',expand=True)
    grid = win.results = ttk.Treeview(box, show='headings', selectmode='browse', height=6,
                                      columns=('line','name','queue','progress','status'))
    scroll = ttk.Scrollbar(box,command=grid.yview)
    grid.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y')
    grid.pack(fill='both',expand=True)
    headings = [tr('Dòng','Line'),tr('Tên tệp','File'),tr('Hàng đợi','Queue'),tr('Đã tải','Received'),tr('Kết quả','Result')]
    for k,label,w in zip(grid['columns'],headings,(65,216,118,85,180)):
        grid.heading(k,text=label,anchor='w')
        grid.column(k,width=w,minwidth=52,anchor='w',stretch=k=='name')
    grid.tag_configure('chosen',foreground=app.c['primary'])
    grid.tag_configure('inactive',foreground=app.c['muted'])
    labels = {
        'repeat': tr('Link trùng','Duplicate link'), 'unmatched':tr('Không khớp','No match'),
        'invalid':tr('Link không hợp lệ','Invalid link'), 'folder':tr('Thiếu thư mục','Folder missing'),
        'exists':tr('Tệp đã tồn tại','File exists'), 'ineligible':tr('Chưa thể ghép','Unavailable')}
    chosen = set()
    win.rows = ()
    win.restored = ()
    def page(n, heading, hint):
        title.configure(text=heading)
        step.configure(text=tr('Bước ', 'Step ')+str(n)+' / 3')
        sub.configure(text=hint)
        note.configure(foreground=app.c['muted'])
    def entry():
        page(1,tr('Khôi phục liên kết','Restore links'),
             tr('Dán mỗi liên kết vào một dòng. VietFetch sẽ đối chiếu với các lượt đang cần URL.',
                'Paste one link per line to match downloads that need a URL.') if scope is None else
             tr('Chỉ đối chiếu các lượt đã chọn. Dán mỗi liên kết vào một dòng.',
                'Only the selected downloads will be checked. Paste one link per line.'))
        review.pack_forget()
        edit.pack(fill='both', expand=True)
        note.configure(text=tr('Đối chiếu trên máy. Liên kết chỉ được giữ cho phiên này. Chưa có tệp nào được tải.',
                               'Matching is local. Links stay in this session. No download starts.'))
        primary.configure(text=tr('Xem trước','Preview'),command=preview,state='normal')
        back.configure(text=app.t('cancel'), command=win.destroy)
        links.focus_set()

    def draw():
        for i,r in enumerate(win.rows):
            marked = r.task in chosen
            result = labels.get(r.status)
            if r.ready:
                result = tr('Đã khớp','Matched')
                if r.multiple:
                    result = tr('Cùng nguồn','Shared source')
                if r.height:
                    result += ' · '+str(r.height)+'p'
                if r.scheduled:
                    result += tr(' · Có lịch',' · Schedule')
            prefix = ('✓  ' if marked else '○  ') if r.ready else '    '
            values = (prefix+str(r.line),r.name or '—',r.queue or '—',human(r.size) if r.task else '—',result)
            tags = ('chosen',) if marked else (() if r.ready else ('inactive',))
            if grid.exists(str(i)):
                grid.item(str(i),values=values,tags=tags)
            else:
                grid.insert('','end',iid=str(i),values=values,tags=tags)
        matched = sum(r.ready for r in win.rows)
        skipped = len(win.rows)-matched
        counts.configure(text=(f'{matched} tệp khớp    ·    Đã chọn {len(chosen)}    ·    Bỏ qua {skipped}' if vi else
                               f'{matched} matched    ·    {len(chosen)} selected    ·    {skipped} skipped'))
        primary.configure(state='normal' if chosen else 'disabled')

    def toggle(i):
        if win.restored or i=='':
            return
        match = win.rows[int(i)]
        if match.ready:
            chosen.symmetric_difference_update({match.task})
            draw()
    def click(e):
        if grid.identify_region(e.x,e.y)=='cell':
            toggle(grid.identify_row(e.y))
    grid.bind('<Button-1>',click)
    grid.bind('<space>',lambda e:(toggle(grid.focus()),'break')[1])
    win.toggle = toggle

    def preview():
        try:
            win.rows = relink.preview(app.engine,links.get('1.0','end-1c'),scope)
        except DownloadError as exc:
            note.configure(text=diagnostic(exc,app.lang), foreground=app.c['danger'])
            return
        edit.pack_forget()
        review.pack(fill='both',expand=True)
        page(2,tr('Chọn tệp cần khôi phục','Choose downloads to restore'),
             tr('Bấm vào dòng để chọn hoặc bỏ chọn. Nếu một link khớp nhiều tệp, hãy tự chọn các tệp cần dùng.',
                'Click a row to toggle it. When a link matches multiple files, select the ones you want.'))
        chosen.clear()
        chosen.update(r.task for r in win.rows if r.ready and not r.multiple)
        grid.delete(*grid.get_children())
        primary.configure(text=tr('Khôi phục','Restore'),command=submit)
        back.configure(text=tr('Sửa liên kết','Edit links'),command=entry)
        note.configure(text=tr('Các lượt khôi phục sẽ tạm dừng, giữ tên tệp, chất lượng và giới hạn tốc độ. Lịch cũ cần xác nhận lại.',
                               'Restored items stay paused. File names, quality and limits are preserved. Reconfirm existing schedules.'))
        draw()
        if grid.get_children():
            grid.focus('0')
        grid.focus_set()

    def reveal():
        ids = win.restored
        win.destroy()
        app.clear_filters()
        ids = [k for k in ids if app.tree.exists(k)]
        if ids:
            app.tree.selection_set(*ids)
            app.tree.focus(ids[0])
            app.tree.see(ids[0])
            app.on_select()

    def submit():
        if not chosen or win.restored:
            return
        try:
            picks=tuple(r for r in win.rows if r.ready and r.task in chosen)
            win.restored = relink.apply(app.engine,links.get('1.0','end-1c'),picks,scope)
        except (DownloadError,OSError,sqlite3.Error) as exc:
            note.configure(text=diagnostic(exc,app.lang) if isinstance(exc,DownloadError) else
                           tr('Không thể cập nhật thư viện. Hãy kiểm tra lại.','Could not update the library. Check again.'),
                           foreground=app.c['danger'])
            primary.configure(state='disabled')
            return
        links.delete('1.0','end')
        app.refresh()
        page(3,tr('Đã khôi phục liên kết','Links restored'),
             tr('Chọn Xem lượt tải để quay lại danh sách. Chỉ bấm Tiếp tục khi bạn muốn bắt đầu tải.',
                'Show the restored items and choose Resume when you are ready.'))
        counts.configure(text=tr('Đang tạm dừng','Paused')+'  ·  '+str(len(win.restored)))
        for i,r in enumerate(win.rows):
            if r.task not in chosen:
                grid.delete(str(i))
            else:
                grid.set(str(i),'status',tr('Chờ xác nhận lịch','Review schedule') if r.scheduled else app.t('paused'))
        back.configure(text=app.t('close'),command=win.destroy)
        primary.configure(text=tr('Xem lượt tải','Show downloads'), command=reveal)
        note.configure(text=tr('Video tải lại từ đầu. Tệp tải theo phân đoạn sẽ được kiểm tra trước khi tiếp tục.',
                               'Videos restart from the beginning. File segments are checked before resuming.'))
        primary.focus_set()
    win.bind('<Escape>',lambda e:win.destroy())
    entry()
    if initial:
        links.insert('1.0',initial)
        preview()
    return win
