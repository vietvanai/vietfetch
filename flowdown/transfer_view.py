"""Live transfer window. A window follows one ID independently of table filters."""
import tkinter as tk
from tkinter import ttk

from .messages import diagnostic
from .dashboard import Graph
from .video_recovery import RecoveryCard, can_review


def percent(done, total, complete=False):
    if complete:
        return 100
    if not total:
        return None
    return max(0, min(100, 100 * done / total))


def parts_for(row):
    if row['state'] not in ('downloading', 'verifying'):
        return ()
    if row['mode'] == 'single':
        return ((row['downloaded'], row['total']),)
    return row.get('segments', ())


class TransferWindow(tk.Toplevel):
    def __init__(self, app, download_id, human, eta):
        super().__init__(app.root)
        self.app, self.download_id = app, download_id
        self.human, self.eta = human, eta
        self.transient(app.root)
        self.title('VietFetch · ' + app.t('monitor'))
        self.configure(bg=app.c['bg'])
        self.minsize(600, 580)
        self.geometry('650x610')
        body = ttk.Frame(self, padding=20)
        body.pack(fill='both', expand=True)
        self.name = ttk.Label(body, font=('TkDefaultFont', 13, 'bold'), width=1)
        self.name.pack(fill='x')
        self.status = ttk.Label(body, style='Muted.TLabel')
        self.status.pack(anchor='w', pady=(6, 12))
        self.bar = ttk.Progressbar(body, maximum=100)
        self.bar.pack(fill='x')
        metrics = ttk.Frame(body)
        metrics.pack(fill='x', pady=14)
        self.metrics = []
        for index, key in enumerate(('progress', 'average_speed', 'eta')):
            metrics.columnconfigure(index, weight=1, uniform='metrics')
            ttk.Label(metrics, text=app.t(key), style='Muted.TLabel').grid(row=0, column=index, sticky='w')
            label = ttk.Label(metrics, font=('TkDefaultFont', 10, 'bold'))
            label.grid(row=1, column=index, sticky='w', pady=4)
            self.metrics.append(label)
        controls = ttk.Frame(body)
        controls.pack(side='bottom', fill='x', pady=(12, 0))
        ttk.Button(controls, text=app.t('close'), command=self.destroy).pack(side='right')
        ttk.Button(controls,text='Thu nhỏ' if app.lang=='vi' else 'Mini',style='Nav.TButton',
                   command=lambda:(app.open_mini(self.download_id),self.destroy())).pack(side='right',padx=5)
        self.action = ttk.Button(controls, style='Primary.TButton', command=self.run_action)
        self.action.pack(side='left')
        ttk.Button(controls, text=app.t('speed_edit'),
                   command=lambda: app.queue_dialog(self.download_id)).pack(side='left', padx=6)
        self.hint = ttk.Label(body, style='Muted.TLabel', wraplength=485, justify='left')
        self.hint.pack(side='bottom', fill='x', pady=(8, 0))
        self.recovery = RecoveryCard(body, app, download_id)
        self.graph = Graph(body, app, human)
        self.graph.pack(fill='x', pady=(0,10))
        self.tabs = ttk.Notebook(body, style='Transfer.TNotebook')
        self.tabs.pack(fill='both', expand=True)
        self.chart = tk.Canvas(self.tabs, bg=app.c['panel'], highlightthickness=0, height=150)
        self.connections = tk.Canvas(self.tabs, bg=app.c['panel'], highlightthickness=0, height=150)
        self.tabs.add(self.chart, text=app.t('segments'))
        self.tabs.add(self.connections, text='Tốc độ từng luồng' if app.lang=='vi' else 'Worker speeds')
        self.connections.bind('<Configure>', self.draw_workers)
        self.worker_rates = ()
        self.parts = ()
        self.last_render = None
        self.chart.bind('<Configure>', self.draw)
        self.render(app.current[download_id])

    def run_action(self):
        row = self.app.current.get(self.download_id)
        if not row or self.app.closing:
            return
        state = row['state']
        if state in ('downloading', 'queued', 'probing'):
            self.app.action(lambda: self.app.engine.pause(self.download_id))
        elif state in ('paused', 'needs_link', 'error', 'scheduled', 'retry_wait'):
            self.app.resume(self.download_id, self)
        elif state == 'completed':
            self.app.show_folder(self.download_id)

    def render(self, row):
        if row is None:
            self.destroy()
            return
        rates = self.app.rates.get(self.download_id)
        self.graph.show(rates)
        workers = rates.workers if rates else ()
        if workers != self.worker_rates:
            self.worker_rates = workers
            self.draw_workers()
        signature = tuple(row.get(k) for k in ('state', 'name', 'mode', 'total', 'downloaded',
                                                'speed', 'segments', 'error', 'speed_limit', 'video_height'))
        if signature == self.last_render:
            return
        self.last_render = signature
        t, state = self.app.t, row['state']
        n, total = row['downloaded'], row['total']
        pct = percent(n, total, state == 'completed')
        rate = row.get('speed', 0) if state == 'downloading' else 0
        self.name.configure(text=row['name'])
        label = self.app.status(state)
        if pct is not None:
            label += f'   ·   {pct:.1f}%'
        cap = self.human(row['speed_limit']) + '/s' if row['speed_limit'] else t('unlimited')
        self.status.configure(text=f"{label}   ·   {t('cap')}: {cap}")
        self.bar['value'] = pct or 0
        values = (self.human(n) + ' / ' + self.human(total),
                  self.human(rate) + '/s' if rate else '—',
                  self.eta((total - n) / rate) if rate and total is not None else '—')
        for widget, value in zip(self.metrics, values):
            widget.configure(text=value)
        key = {'completed':'folder', 'error':'retry_action', 'needs_link':'refresh',
               'paused':'resume', 'scheduled':'resume', 'retry_wait':'resume'}.get(state, 'pause')
        self.action.configure(text=t(key), state='disabled' if state in ('pausing', 'verifying') else 'normal')
        if can_review(self.app.engine, row):
            self.graph.pack_forget()
            self.tabs.pack_forget()
            self.recovery.show(row)
            self.recovery.pack(fill='both', expand=True, pady=(4, 0))
            self.action.configure(text='Kiểm tra lại' if self.app.lang == 'vi' else 'Recheck video')
            self.hint.configure(text='Kiểm tra lại chỉ đọc thông tin video. Bạn quyết định khi nào tải lại.'
                                if self.app.lang == 'vi' else 'Rechecking only reads metadata. You decide when to retry.')
            return
        if self.recovery.winfo_manager():
            self.recovery.pack_forget()
            self.graph.pack(fill='x', pady=(0, 10))
            self.tabs.pack(fill='both', expand=True)
        self.hint.configure(text=diagnostic(row['error'], self.app.lang) if row['error'] else t('monitor_hint'))
        self.parts = parts_for(row)
        self.tabs.tab(0, text=t('segments') + (f' ({len(self.parts)})' if self.parts else ''))
        self.fallback = self.app.status(state) if state != 'downloading' else t('await_data')
        self.draw()

    def draw_workers(self, event=None):
        canvas, c = self.connections, self.app.c
        w, h = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete('all')
        if not self.worker_rates:
            canvas.create_text(w/2,h/2,text=self.app.t('await_data'),fill=c['muted'])
            return
        peak = max(1, max(self.worker_rates))
        columns = 2 if len(self.worker_rates)>8 else 1
        rows = (len(self.worker_rates)+columns-1)//columns
        for i, speed in enumerate(self.worker_rates):
            col, line = divmod(i, rows)
            x, y = col*w/columns+12, (line+.5)*min(36,h/rows)
            end = (col+1)*w/columns-12
            canvas.create_text(x,y,text=f'{i+1:02}',anchor='w',fill=c['muted'])
            left, right = x+28, end-112
            canvas.create_rectangle(left,y-3,right,y+3,fill=c['line'],outline='')
            if speed:
                canvas.create_rectangle(left,y-3,left+(right-left)*speed/peak,y+3,fill=c['primary'],outline='')
            canvas.create_text(end,y,text=self.human(speed)+'/s',anchor='e',fill=c['text'])

    def draw(self, event=None):
        canvas, colors = self.chart, self.app.c
        w, h = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete('all')
        if not self.parts:
            canvas.create_text(w/2, h/2, text=self.fallback, fill=colors['muted'])
            return
        columns = 4 if len(self.parts) > 16 else 2 if len(self.parts) > 8 else 1
        rows = (len(self.parts) + columns - 1) // columns
        step = min(34, h / rows)
        for i, (done, size) in enumerate(self.parts):
            col, line = divmod(i, rows)
            x, y = col * w / columns + 12, (line + .5) * step
            end = (col + 1) * w / columns - 12
            pct = percent(done, size)
            canvas.create_text(x, y, text=f'{i+1:02}', anchor='w', fill=colors['muted'])
            left, right = x + 26, end - 78
            canvas.create_rectangle(left, y-4, right, y+4, fill=colors['line'], outline='')
            if pct:
                canvas.create_rectangle(left, y-4, left+(right-left)*pct/100, y+4,
                                        fill=colors['primary'], outline='')
            canvas.create_text(end, y, anchor='e', fill=colors['text'],
                               text=f'{pct:.1f}%' if pct is not None else self.human(done))
