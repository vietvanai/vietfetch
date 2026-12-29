"""Rolling aggregate samples, kept in memory for this session only."""
from collections import deque
from time import monotonic
import tkinter as tk
from tkinter import ttk


class History:
    def __init__(self):
        self.samples = deque(maxlen=900)
        self.previous = {}
        self.last = None

    def sample(self, rows, now=None):
        now = monotonic() if now is None else now
        if self.last is not None and now-self.last<.35:
            return
        current = {}
        delta = 0
        for row in rows:
            key = row['id']
            n = row['downloaded']
            if row['state']=='downloading':
                current[key] = (row.get('started'),n)
            elif row['state'] not in ('completed','verifying','paused'):
                continue
            old = self.previous.get(key)
            if old and (key not in current or old[0]==current[key][0]):
                delta += max(0,n-old[1])
        if self.last is not None:
            self.samples.append((now,delta/(now-self.last)))
        self.previous,self.last = current,now
        while self.samples and now-self.samples[0][0]>300:
            self.samples.popleft()


def open_statistics(app, human):
    vi = app.lang=='vi'
    title = 'Thống kê tải xuống' if vi else 'Download statistics'
    win = app.dialog(title,700,525)
    win.minsize(660,510)
    body = ttk.Frame(win,padding=20)
    body.pack(fill='both',expand=True)
    top = ttk.Frame(body)
    top.pack(fill='x')
    ttk.Label(top,text=title,style='Heading.TLabel').pack(side='left')
    period = tk.IntVar(win,value=60)
    buttons = {}
    for seconds,label in [(300,'5 phút' if vi else '5 min'),(60,'1 phút' if vi else '1 min')]:
        buttons[seconds] = ttk.Button(top,text=label,width=8,command=lambda s=seconds: select(s))
        buttons[seconds].pack(side='right',padx=2)
    ttk.Label(body,text='Tất cả lượt tải · Lịch sử trong phiên này' if vi else 'All downloads · Current session history',
              style='Muted.TLabel').pack(anchor='w',pady=(3,14))
    def cards(labels):
        frame = ttk.Frame(body)
        frame.pack(fill='x')
        values = []
        for i,label in enumerate(labels):
            frame.columnconfigure(i,weight=1,uniform='card')
            card = ttk.Frame(frame,style='Panel.TFrame',padding=12)
            card.grid(row=0,column=i,sticky='ew',padx=2)
            ttk.Label(card,text=label,style='Panel.TLabel',foreground=app.c['muted']).pack(anchor='w')
            value = ttk.Label(card,style='Panel.TLabel',font=('TkDefaultFont',14,'bold'))
            value.pack(anchor='w',pady=(4,0))
            values.append(value)
        return values
    speeds = cards(('Tốc độ tổng','Trung bình','Cao nhất') if vi else ('Total speed','Average','Peak'))
    lower = ttk.Frame(body)
    lower.pack(side='bottom',fill='x',pady=(10,0))
    from .history_view import open_history
    ttk.Button(lower,text='Lịch sử' if app.lang=='vi' else 'History',style='Nav.TButton',
               command=lambda:(win.destroy(),open_history(app,human))).pack(side='right',padx=4)
    ttk.Button(lower,text=app.t('close'),command=win.destroy).pack(side='right')
    note = ttk.Label(lower,style='Muted.TLabel')
    note.pack(side='left')
    canvas = tk.Canvas(body,width=1,height=195,highlightthickness=0,bg=app.c['panel'])
    canvas.pack(fill='both',expand=True,pady=10)
    counts = cards(('Đang tải','Hoàn tất','Dung lượng đã tải') if vi else ('Downloading','Completed','Bytes received'))
    def render(event=None):
        window = period.get()
        history = app.history.samples
        latest = history[-1][0] if history else 0
        points = [(t,v) for t,v in history if latest-t<=window]
        values = [v for t,v in points]
        peak = max(values,default=0)
        for label, number in zip(speeds,(values[-1] if values else 0,sum(values)/max(1,len(values)),peak)):
            label.configure(text=human(number)+'/s' if values else '—')
        rows = list(app.current.values())
        for label,value in zip(counts,(sum(r['state']=='downloading' for r in rows),
                                      sum(r['state']=='completed' for r in rows),
                                      human(sum(r['downloaded'] for r in rows)))):
            label.configure(text=str(value))
        note.configure(text=f"{len(rows)} {app.t('files')}   ·   {app.t('paused')} {sum(r['state']=='paused' for r in rows)}   ·   {app.t('queued')} {sum(r['state']=='queued' for r in rows)}")
        canvas.delete('all')
        left,right,bottom = 108,canvas.winfo_width()-34,canvas.winfo_height()-28
        if right<=left or bottom<=25:
            return
        c = app.c
        for i in range(5):
            x = left+(right-left)*i/4
            y = bottom-(bottom-18)*i/4
            canvas.create_line(left,y,right,y,fill=c['line'])
            if i==0 or peak:
                canvas.create_text(left-10,y,text=human(peak*i/4)+'/s',anchor='e',fill=c['muted'])
            canvas.create_text(x,bottom+15,text=f'−{int(window*(4-i)/4)} s' if i<4 else ('Hiện tại' if vi else 'Now'),fill=c['muted'])
        xy = [(right-(latest-t)*(right-left)/window,bottom-(bottom-18)*v/max(1,peak)) for t,v in points]
        if len(xy)>1:
            canvas.create_polygon([(xy[0][0],bottom),*xy,(right,bottom)],fill=c['selected'])
            canvas.create_line(xy,width=2,fill=c['primary'])
    def select(seconds):
        period.set(seconds)
        for key,button in buttons.items():
            button.configure(style='Primary.TButton' if seconds==key else 'TButton')
        render()
    canvas.bind('<Configure>',render)
    select(60)
    win.select_period = select
    app.render_statistics = render
    def clear(event):
        if event.widget is win:
            app.render_statistics = None
    win.bind('<Destroy>',clear,add='+')
    return win
