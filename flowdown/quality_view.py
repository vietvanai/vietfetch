"""Non-blocking format lookup. Only the height ceiling is kept with a task."""
from queue import SimpleQueue, Empty
from threading import Thread
import tkinter as tk
from tkinter import ttk

from . import video
from .messages import diagnostic
from .engine import DownloadError


class Quality:
    def __init__(self,app,parent,source,options,balance):
        self.app,self.source,self.options,self.balance=app,source,options,balance
        self.key=None
        self.lookup=None
        self.vi=vi=app.lang=='vi'
        frame=self.panel=ttk.Frame(parent,style='Panel.TFrame',padding=(12,8))
        frame.columnconfigure(0,weight=1)
        ttk.Label(frame,text='Chất lượng video' if vi else 'Video quality',style='Panel.TLabel',
                  font=('TkDefaultFont',10,'bold')).grid(row=0,column=0,sticky='w')
        self.choices=ttk.Combobox(frame,state='readonly',width=23)
        self.choices.grid(row=1,column=0,sticky='ew',pady=(5,2))
        self.inspect=ttk.Button(frame,text='Kiểm tra video' if vi else 'Check video',command=self.probe)
        self.inspect.grid(row=1,column=1,padx=(12,0))
        self.hint=ttk.Label(frame,style='Panel.TLabel',wraplength=590,foreground=app.c['muted'])
        self.hint.grid(row=2,column=0,columnspan=2,sticky='w',pady=(3,0))
        source.trace_add('write',self.refresh)
        self.refresh()

    def fill(self,heights):
        self.values=[0,*heights]
        labels=['Tự động · Tốt nhất' if self.vi else 'Auto · Best available']
        labels.extend(('Tối đa ' if self.vi else 'Up to ')+str(h)+'p' for h in heights)
        self.choices.configure(values=labels)
        self.choices.current(0)

    @property
    def height(self):
        return self.values[max(0,self.choices.current())] if self.key else 0

    def refresh(self,*args):
        try:
            key=video.video_id(self.source.get().strip())
        except ValueError:
            key=None
        if key==self.key:
            return
        self.key=key
        self.lookup=None
        if not key:
            self.panel.grid_remove()
            self.options.grid()
            self.balance.grid()
            return
        self.options.grid_remove()
        self.balance.grid_remove()
        self.panel.grid(row=7,column=0,columnspan=2,sticky='ew',pady=(8,0))
        self.fill(reversed(video.HEIGHTS))
        self.inspect.configure(state='normal')
        self.hint.configure(text='Tự ghép hình và tiếng. Nếu thiếu độ phân giải đã chọn, dùng mức thấp hơn.' if self.vi else
                            'Merges video and audio. Uses a lower resolution if needed.',foreground=self.app.c['muted'])

    def probe(self):
        if not self.key or self.lookup is not None:
            return
        key=self.key
        reply=self.lookup=SimpleQueue()
        self.inspect.configure(state='disabled')
        self.hint.configure(text='Đang tìm chất lượng có sẵn…' if self.vi else 'Checking available formats…',
                            foreground=self.app.c['muted'])
        def check():
            try:
                reply.put(video.inspect_video(key))
            except DownloadError as e:
                reply.put(e)
            except Exception:
                reply.put(DownloadError(video.UNAVAILABLE))
        def done():
            if reply is not self.lookup:
                return
            try:
                result=reply.get_nowait()
            except Empty:
                self.panel.after(150,done)
                return
            self.lookup=None
            self.inspect.configure(state='normal')
            if isinstance(result,Exception):
                self.hint.configure(text=diagnostic(result,self.app.lang),foreground=self.app.c['danger'])
                return
            title,heights=result
            prev=self.height
            self.fill(heights)
            if prev in self.values:
                self.choices.current(self.values.index(prev))
            self.hint.configure(text=title[:62]+'   ·   '+str(heights[0])+'p',foreground=self.app.c['primary'])
        Thread(target=check,daemon=True).start()
        done()
