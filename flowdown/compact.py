"""Non-modal progress and completion surfaces."""
from pathlib import Path
import os
import sys
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
from .transfer_view import percent


class Floating(tk.Toplevel):
    def __init__(self,app,title,width,height,offset=0):
        super().__init__(app.root)
        self.app = app
        self.title(title)
        self.configure(bg=app.c['panel'])
        self.attributes('-topmost',True)
        self.resizable(False,False)
        x = max(0,self.winfo_screenwidth()-width-24)
        y = max(36,self.winfo_screenheight()-height-92-offset)
        self.geometry(f'{width}x{height}+{x}+{y}')
        self.body = ttk.Frame(self,style='Panel.TFrame',padding=(16,12))
        self.body.pack(fill='both',expand=True)
        self.bind('<Escape>',lambda e:self.destroy())


class Mini(Floating):
    def __init__(self,app,key,human,eta):
        super().__init__(app,'VietFetch · '+('Thu nhỏ' if app.lang=='vi' else 'Mini'),414,166)
        self.key,self.human,self.eta = key,human,eta
        line = ttk.Frame(self.body,style='Panel.TFrame')
        line.pack(fill='x')
        self.pct = ttk.Label(line,style='Panel.TLabel',foreground=app.c['primary'],font=('TkDefaultFont',14,'bold'))
        self.pct.pack(side='right',padx=(8,0))
        self.name = ttk.Label(line,style='Panel.TLabel',width=1,font=('TkDefaultFont',11,'bold'))
        self.name.pack(side='left',fill='x',expand=True)
        self.bar = ttk.Progressbar(self.body,maximum=100)
        self.bar.pack(fill='x',pady=(10,6))
        self.caption = ttk.Label(self.body,style='Panel.TLabel',foreground=app.c['muted'])
        self.caption.pack(anchor='w')
        actions = ttk.Frame(self.body,style='Panel.TFrame')
        actions.pack(side='bottom',fill='x')
        self.action = ttk.Button(actions,style='Nav.Primary.TButton',command=self.toggle)
        self.action.pack(side='left')
        ttk.Button(actions,text=app.t('monitor'),command=self.expand,style='Nav.TButton').pack(side='right')
        ttk.Button(actions,text=app.t('close'),style='Nav.TButton',command=self.destroy).pack(side='right',padx=6)
        self.render(app.current.get(key))

    def expand(self):
        self.app._show_from_tray()
        self.app.open_monitor(self.key)
        self.destroy()

    def toggle(self):
        row = self.app.current.get(self.key)
        if not row or self.app.closing:
            return
        if row['state'] in ('downloading','queued','probing'):
            self.app.action(lambda:self.app.engine.pause(self.key))
        elif row['state']=='completed':
            self.app.show_folder(self.key)
        else:
            self.app.resume(self.key,self)

    def render(self,row):
        if not row:
            self.destroy()
            return
        st = row['state']
        n,total = row['downloaded'],row['total']
        pct = percent(n,total,st=='completed')
        self.pct.configure(text=f'{pct:.1f}%' if pct is not None else '—')
        self.name.configure(text=row['name'])
        self.bar.configure(value=pct or 0)
        speed = row.get('speed',0) if st=='downloading' else 0
        text = self.human(n)+' / '+self.human(total)
        if speed:
            text += '   ·   '+self.human(speed)+'/s'
            if total:
                text += '   ·   '+self.eta(max(0,total-n)/speed)
        else:
            text += '   ·   '+self.app.status(st)
        self.caption.configure(text=text)
        key = 'folder' if st=='completed' else 'pause' if st in ('queued','probing','downloading','pausing','verifying') else 'resume'
        self.action.configure(text=self.app.t(key),state='disabled' if st in ('pausing','verifying') else 'normal')


def open_completed(app,row,parent):
    path = Path(row['target'])
    vi = app.lang=='vi'
    if row['state']!='completed' or path.is_symlink() or not path.is_file():
        messagebox.showwarning('VietFetch','Không tìm thấy tệp gốc.' if vi else 'Original file unavailable.',parent=parent)
        return
    # A downloaded file can invoke an application. Never open on completion alone.
    if not messagebox.askyesno('VietFetch',('Chỉ mở tệp nếu bạn tin cậy nguồn tải. Mở tệp này?' if vi else
                               'Only open downloads from a trusted source. Open this file?')+'\n\n'+str(path),
                               parent=parent,default='no'):
        return
    try:
        if sys.platform=='win32':
            os.startfile(str(path))
        else:
            subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(path)])
    except OSError:
        messagebox.showerror('VietFetch','Không thể mở tệp.' if vi else 'Could not open file.',parent=parent)


class Completion(Floating):
    def __init__(self,app,rows,human):
        vi = app.lang=='vi'
        super().__init__(app,'VietFetch',434,184,210 if app.mini else 0)
        row = rows[-1]
        title = ('Đã tải xong' if vi else 'Download complete')
        if len(rows)>1:
            title = (f'Đã tải xong {len(rows)} tệp' if vi else f'{len(rows)} downloads complete')
        ttk.Label(self.body,text='✓  '+title,style='Panel.TLabel',foreground=app.c['primary'],
                  font=('TkDefaultFont',13,'bold')).pack(anchor='w')
        ttk.Label(self.body,text=row['name'],style='Panel.TLabel',font=('TkDefaultFont',11,'bold')).pack(anchor='w',pady=(8,4))
        ttk.Label(self.body,text=human(row['downloaded'])+'   ·   '+Path(row['target']).parent.name,
                  style='Panel.TLabel',foreground=app.c['muted']).pack(anchor='w')
        buttons = ttk.Frame(self.body,style='Panel.TFrame')
        buttons.pack(side='bottom',fill='x')
        def act(fn):
            if self.timer:
                self.after_cancel(self.timer)
                self.timer = None
            fn()
            if self.winfo_exists():
                self.destroy()
        def reveal():
            app._show_from_tray()
            app.clear_filters()
            app.set_filter('completed')
        if len(rows)==1:
            ttk.Button(buttons,text='Mở tệp' if vi else 'Open file',style='Nav.Primary.TButton',
                       command=lambda:act(lambda:open_completed(app,row,self))).pack(side='left')
            ttk.Button(buttons,text=app.t('folder'),style='Nav.TButton',
                       command=lambda:act(lambda:app.show_folder(row['id']))).pack(side='left',padx=6)
        else:
            ttk.Button(buttons,text='Xem danh sách' if vi else 'View downloads',style='Nav.Primary.TButton',
                       command=lambda:act(reveal)).pack(side='left')
        ttk.Button(buttons,text=app.t('close'),style='Nav.TButton',command=self.destroy).pack(side='right')
        self.timer = self.after(12000,self.dismiss)
        self.bind('<Destroy>',self.cleanup,add='+')

    def dismiss(self):
        self.timer = None
        self.destroy()

    def cleanup(self,event):
        if event.widget is self:
            if self.timer:
                self.after_cancel(self.timer)
                self.timer=None
            if self.app.toast is self:
                self.app.toast = None
