"""Desktop telemetry and column controls. No persistent transfer history."""
from collections import deque
from time import monotonic
import tkinter as tk
from tkinter import ttk


class Rates:
    def __init__(self):
        self.history = deque(maxlen=100)
        self.session = None
        self.workers = ()

    def sample(self, row, now):
        session = row.get('started', 0)
        counters = (row['downloaded'],) if row.get('mode')=='single' else row.get('worker_bytes', ())
        if self.session != session:
            self.session = session
            self.history.clear()
            self.workers = ()
        elif now - self.when < .35:
            return
        else:
            dt = now - self.when
            self.workers = tuple(max(0, n - (self.previous[i] if i < len(self.previous) else 0))/dt
                                 for i, n in enumerate(counters))
            self.history.append((now, sum(self.workers)))
            while self.history and now - self.history[0][0] > 30:
                self.history.popleft()
        self.when, self.previous = now, counters


def sample_active(app, rows):
    now = monotonic()
    active = {}
    for row in rows:
        if row['state'] == 'downloading':
            rates = app.rates.get(row['id']) or Rates()
            rates.sample(row, now)
            active[row['id']] = rates
    app.rates = active


class Graph(tk.Canvas):
    def __init__(self, parent, app, human):
        super().__init__(parent, height=78, width=1, highlightthickness=0, bg=app.c['panel'])
        self.app, self.human = app, human
        self.points = ()
        self.bind('<Configure>', self.draw)

    def show(self, rates):
        points = tuple(rates.history) if rates else ()
        if points != self.points:
            self.points = points
            self.draw()

    def draw(self, event=None):
        c = self.app.c
        w, h = self.winfo_width(), self.winfo_height()
        self.delete('all')
        if w < 30 or h < 36:
            return
        self.create_text(6, 12, anchor='w', fill=c['muted'], text=self.app.t('speed')+' · 30 s')
        label = self.human(self.points[-1][1])+'/s' if self.points else '—'
        self.create_text(w-6, 12, anchor='e', fill=c['primary'], text=label)
        for y in (28, (h+22)/2, h-6):
            self.create_line(6, y, w-6, y, fill=c['line'])
        if len(self.points) > 1:
            peak = max(1, max(v for _, v in self.points))
            xy = [(w-6-(w-12)*(self.points[-1][0]-t)/30, h-6-(h-34)*v/peak)
                  for t, v in self.points]
            self.create_polygon([(xy[0][0], h-6), *xy, (w-6, h-6)], fill=c['selected'])
            self.create_line(xy, width=2, fill=c['primary'])


class RowBars:
    """Reuse a pool of bars only for rows currently inside the viewport."""
    def __init__(self, app, vertical, horizontal):
        self.app, self.tree = app, app.tree
        self.pool = []
        self.pending = None
        self.tree.bind('<Destroy>', self.cancel, add='+')
        def move(scroll):
            def changed(first, last):
                scroll.set(first, last)
                self.schedule()
            return changed
        self.tree.configure(yscrollcommand=move(vertical), xscrollcommand=move(horizontal))
        for event in ('<Configure>', '<B1-Motion>', '<ButtonRelease-1>'):
            self.tree.bind(event, self.schedule, add='+')

    def schedule(self, event=None):
        if self.pending is None:
            self.pending = self.tree.after_idle(self.draw)

    def cancel(self, event):
        # Tk removes widget commands at destruction, but idle events are global.
        if self.pending is not None:
            self.tree.after_cancel(self.pending)
            self.pending = None

    def new_bar(self):
        tree = self.tree
        bar = tk.Canvas(tree, height=7, highlightthickness=0, bg=self.app.c['line'])
        def forward(event):
            tree.event_generate('<ButtonPress-%s>' % event.num, x=bar.winfo_x()+event.x,
                                y=bar.winfo_y()+event.y, state=event.state)
        bar.bind('<ButtonPress>', forward)
        bar.bind('<ButtonRelease>', lambda e: tree.event_generate('<ButtonRelease-%s>' % e.num,
                 x=bar.winfo_x()+e.x, y=bar.winfo_y()+e.y, state=e.state))
        bar.bind('<MouseWheel>', lambda e: tree.event_generate('<MouseWheel>', delta=e.delta, state=e.state))
        self.pool.append(bar)

    def draw(self):
        self.pending = None
        tree = self.tree
        used = 0
        if 'progress' in tree['displaycolumns']:
            ids = dict.fromkeys(tree.identify_row(y) for y in range(1, tree.winfo_height(), 16))
            for key in ids:
                row = self.app.current.get(key)
                if not row or not (row['total'] or row['state']=='completed'):
                    continue
                box = tree.bbox(key, 'progress')
                if not box:
                    continue
                x, y, width, height = box
                if x+width < 0 or x >= tree.winfo_width():
                    continue
                if used == len(self.pool):
                    self.new_bar()
                bar = self.pool[used]
                used += 1
                size = max(1, width-80)
                done = row['state']=='completed'
                fraction = 1 if done else min(1, row['downloaded']/row['total'])
                color = '#32A36C' if done else self.app.c['muted' if row['state']=='paused' else 'primary']
                pixels = round(size*fraction)
                signature = (x, y, size, height, pixels, color)
                if getattr(bar, 'rendered', None) != signature:
                    bar.rendered = signature
                    bar.place(x=x+8, y=y+(height-7)//2, width=size, height=7)
                    bar.delete('all')
                    if pixels:
                        bar.create_rectangle(0, 0, pixels, 7, fill=color, outline='')
        for bar in self.pool[used:]:
            if getattr(bar, 'rendered', None) is not None:
                bar.rendered = None
                bar.place_forget()


def choose_columns(app):
    from . import layout
    vi = app.lang=='vi'
    title = 'Bố cục bảng tải' if vi else 'Download table layout'
    win = app.dialog(title, 580, 606)
    win.minsize(580,606)
    body = ttk.Frame(win,padding=16)
    body.pack(fill='both',expand=True)
    ttk.Label(body,text=title,style='Heading.TLabel').pack(anchor='w')
    ttk.Label(body,text='Ghi nhớ sau khi mở lại. Chế độ vừa cửa sổ tự co tên tệp và ẩn cột thiếu chỗ.'
              if vi else 'Saved across restarts. Fit mode resizes names and hides columns as needed.',
              style='Muted.TLabel', wraplength=540).pack(anchor='w',pady=(4,8))
    actions = ttk.Frame(body)
    actions.pack(side='bottom',fill='x')
    grid = ttk.Frame(body)
    grid.pack(fill='x')
    grid.columnconfigure(0,weight=1)
    for col, label in enumerate(('Hiển thị','Rộng (px)','Thứ tự') if vi else ('Visible','Width (px)','Order')):
        ttk.Label(grid,text=label,style='Muted.TLabel').grid(row=0,column=col,columnspan=2 if col==2 else 1,sticky='w',padx=6)
    order = list(app.preferred_order or app.column_order)
    checks, widths, controls = {}, {}, {}
    full = tk.BooleanVar(win,value=app.full_table)
    def arrange():
        for pos,key in enumerate(order):
            for col, widget in enumerate(controls[key]):
                widget.grid(row=pos+1,column=col,padx=5,pady=0,sticky='w')
            controls[key][2].configure(state='disabled' if pos<2 else 'normal')
            controls[key][3].configure(state='disabled' if pos in (0,len(order)-1) else 'normal')
    def move(key,step):
        i = order.index(key)
        order[i],order[i+step] = order[i+step],order[i]
        arrange()
    for key in order:
        checks[key] = tk.BooleanVar(win,value=key not in app.hidden_columns)
        widths[key] = tk.StringVar(win,value=str(app.widths.get(key,layout.DEFAULTS[key])))
        check = ttk.Checkbutton(grid,text=app.t(key),variable=checks[key],style='Column.TCheckbutton')
        if key=='file':
            check.state(['disabled'])
        controls[key] = (check,ttk.Spinbox(grid,from_=layout.MINIMUM[key],to=1200,width=7,
                                        textvariable=widths[key],style='Width.TSpinbox'),
                         ttk.Button(grid,text='↑',width=3,style='Move.TButton',command=lambda k=key:move(k,-1)),
                         ttk.Button(grid,text='↓',width=3,style='Move.TButton',command=lambda k=key:move(k,1)))
    arrange()
    ttk.Checkbutton(body,text='Hiện đủ cột đã chọn, cuộn ngang khi cần' if vi else 'Show all selected columns with horizontal scrolling',
                    variable=full,style='Column.TCheckbutton').pack(anchor='w',pady=5)
    error = ttk.Label(body,foreground=app.c['danger'])
    error.pack(anchor='w')
    def reset():
        order[:] = app.column_order
        for key in order:
            checks[key].set(True)
            widths[key].set(str(layout.DEFAULTS[key]))
        full.set(False)
        error.configure(text='')
        arrange()
    def apply():
        sizes = {}
        for key in order:
            try:
                value = int(widths[key].get())
                if not layout.MINIMUM[key]<=value<=1200:
                    raise ValueError()
            except ValueError:
                error.configure(text=f'{app.t(key)} · {layout.MINIMUM[key]} – 1200 px')
                controls[key][1].focus_set()
                return
            if value!=layout.DEFAULTS[key]:
                sizes[key] = value
        app.widths = sizes
        app.preferred_order = tuple(order) if tuple(order)!=app.column_order else ()
        app.hidden_columns = {key for key, var in checks.items() if not var.get()}
        app.full_table = full.get()
        app.fit_columns()
        win.destroy()
        layout.remember(app)
    ttk.Button(actions,text='Mặc định' if vi else 'Defaults',command=reset).pack(side='left')
    ttk.Button(actions,text='Áp dụng' if vi else 'Apply',style='Primary.TButton',command=apply).pack(side='right')
    ttk.Button(actions,text=app.t('close'),command=win.destroy).pack(side='right',padx=6)
    return win
