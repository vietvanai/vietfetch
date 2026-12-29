"""Local calendar view of the engine's hourly traffic totals."""
from datetime import date, timedelta
import tkinter as tk
from tkinter import ttk


def open_history(app, human):
    vi = app.lang=='vi'
    title = 'Lịch sử tốc độ' if vi else 'Speed history'
    win = app.dialog(title,740,520)
    win.minsize(700,510)
    c = app.c
    body = ttk.Frame(win,padding=20)
    body.pack(fill='both',expand=True)
    top = ttk.Frame(body)
    top.pack(fill='x')
    ttk.Label(top,text=title,style='Heading.TLabel').pack(side='left')
    periods = {}
    for key, label in [('month','Tháng' if vi else 'Month'),('week','Tuần' if vi else 'Week'),('day','Ngày' if vi else 'Day')]:
        periods[key] = ttk.Button(top,text=label,width=7,command=lambda k=key:select(k))
        periods[key].pack(side='right',padx=2)
    nav = ttk.Frame(body)
    nav.pack(fill='x',pady=14)
    ttk.Button(nav,text='‹',width=3,style='Nav.TButton',command=lambda: shift(-1)).pack(side='left')
    caption = ttk.Label(nav,anchor='center',width=25,font=('TkDefaultFont',11,'bold'))
    caption.pack(side='left',padx=8)
    forward = ttk.Button(nav,text='›',width=3,style='Nav.TButton',command=lambda:shift(1))
    forward.pack(side='left')
    ttk.Button(nav,text='Hôm nay' if vi else 'Today',style='Nav.TButton',
               command=lambda:select(period,date.today())).pack(side='right')
    cards = ttk.Frame(body)
    cards.pack(fill='x')
    metrics = []
    for i, label in enumerate(('Trung bình','Cao nhất','Dữ liệu nhận','Hoàn tất') if vi else
                               ('Average','Peak','Received','Completed')):
        cards.columnconfigure(i,weight=1,uniform='metrics')
        card = ttk.Frame(cards,padding=12,style='Panel.TFrame')
        card.grid(row=0,column=i,padx=2,sticky='ew')
        ttk.Label(card,text=label,style='Panel.TLabel',foreground=c['muted']).pack(anchor='w')
        value = ttk.Label(card,style='Panel.TLabel',font=('TkDefaultFont',13,'bold'))
        value.pack(anchor='w',pady=(6,0))
        metrics.append(value)
    foot = ttk.Frame(body)
    foot.pack(side='bottom',fill='x',pady=(10,0))
    ttk.Button(foot,text=app.t('close'),command=win.destroy).pack(side='right')
    hint = ttk.Label(foot,style='Muted.TLabel',wraplength=550)
    hint.pack(side='left')
    detail = ttk.Label(body,style='Muted.TLabel')
    detail.pack(side='bottom',anchor='w')
    canvas = tk.Canvas(body,bg=c['panel'],highlightthickness=0,height=185,width=1)
    canvas.pack(fill='both',expand=True,pady=10)
    day = date.today()
    period = 'day'
    data = []
    hover = None

    def bounds(d):
        if period=='week':
            start = d - timedelta(days=d.weekday())
            return start,start+timedelta(days=6)
        if period=='month':
            start = d.replace(day=1)
            return start,(start+timedelta(days=32)).replace(day=1)-timedelta(days=1)
        return d,d

    def shift(direction):
        start,end = bounds(day)
        select(period,start-timedelta(days=1) if direction<0 else end+timedelta(days=1))

    def select(key, selected=None):
        nonlocal period,day,hover
        period,hover = key,None
        day = min(selected or day,date.today())
        start,end = bounds(day)
        caption.configure(text=start.strftime('%d/%m/%Y') if key=='day' else
                          start.strftime('%m/%Y') if key=='month' else
                          start.strftime('%d/%m')+' – '+end.strftime('%d/%m/%Y'))
        forward.configure(state='disabled' if end>=date.today() else 'normal')
        for k,b in periods.items():
            b.configure(style='Primary.TButton' if k==key else 'TButton')
        refresh()

    def refresh():
        nonlocal data
        data,warning = app.engine.traffic_report(period,day)
        n = sum(x[1] for x in data)
        seconds = sum(x[2] for x in data)
        peak = max(x[3] for x in data)
        files = sum(x[4] for x in data)
        for label,v in zip(metrics,(human(n/seconds)+'/s' if seconds else '—',
                                    human(peak)+'/s' if peak else '—',human(n),str(files))):
            label.configure(text=v)
        note = ('Trung bình theo giây có nhận dữ liệu, gồm cả dữ liệu tải lại.' if vi else
                'Average over seconds receiving data, including retries.')
        if warning:
            note = 'Chưa lưu được thống kê vào ổ đĩa.' if vi else 'Statistics could not be saved to disk.'
        hint.configure(text=note,foreground=c['danger' if warning else 'muted'])
        draw()

    def draw(event=None):
        canvas.delete('all')
        w,h = canvas.winfo_width(),canvas.winfo_height()
        if w<180 or h<60 or not data:
            return
        speeds = [n/sec if sec else 0 for _,n,sec,_,_ in data]
        maximum = max(speeds)
        base = h-28
        step = (w-122)/len(data)
        for i in range(4):
            y = base-(base-20)*i/3
            canvas.create_line(105,y,w-17,y,fill=c['line'])
            if maximum or not i:
                canvas.create_text(96,y,text=human(maximum*i/3)+'/s',anchor='e',fill=c['muted'])
        stride = {'day':3,'week':1,'month':3}[period]
        for i,(label,*_) in enumerate(data):
            x = 105+step*(i+.5)
            if speeds[i]:
                top_y = base-max(2,(base-20)*speeds[i]/maximum)
                r = min(22,step*.32)
                canvas.create_rectangle(x-r,top_y,x+r,base,fill=c['text' if i==hover else 'primary'],outline='')
            if i%stride==0:
                canvas.create_text(x,base+15,text=label+('h' if period=='day' else ''),fill=c['muted'])
        if not maximum:
            canvas.create_text(w/2,h/2,text='Chưa có dữ liệu' if vi else 'No data yet',fill=c['muted'])
        if hover is None:
            detail.configure(text='Di chuột lên cột để xem chi tiết.' if vi else 'Point to a bar for details.')
        else:
            label,n,sec,peak,files = data[hover]
            detail.configure(text=f"{label}{'h' if period=='day' else ''}   ·   {human(speeds[hover])}/s   ·   {human(n)}   ·   {files} {app.t('completed').lower()}")

    def point(event):
        nonlocal hover
        pos = int((event.x-105)*len(data)/max(1,canvas.winfo_width()-122))
        hover = pos if event.x>=105 and 0<=pos<len(data) and event.type!=tk.EventType.Leave else None
        draw()

    canvas.bind('<Configure>',draw)
    canvas.bind('<Motion>',point)
    canvas.bind('<Leave>',point)
    win.select_period = select
    select('day')
    timer = None
    def update():
        nonlocal timer
        refresh()
        timer = win.after(3000,update)
    def cancel(event):
        if event.widget is win and timer:
            win.after_cancel(timer)
    timer = win.after(3000,update)
    win.bind('<Destroy>',cancel,add='+')
    return win
