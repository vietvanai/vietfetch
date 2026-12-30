"""Non-blocking format lookup. Only the height ceiling is kept with a task."""
from queue import SimpleQueue, Empty
from threading import Thread
import webbrowser
from tkinter import ttk

from . import video
from .messages import diagnostic
from .engine import DownloadError


class Quality:
    def __init__(self,app,parent,source,options,balance,suggest):
        self.app,self.source,self.options,self.balance=app,source,options,balance
        self.suggest=suggest
        self.blocker=None
        self.info=None
        self.key=None
        self.lookup=None
        self.vi=vi=app.lang=='vi'
        frame=self.panel=ttk.Frame(parent,style='Panel.TFrame',padding=(12,8))
        frame.columnconfigure(0,weight=1)
        self.heading=ttk.Label(frame,style='Panel.TLabel',font=('TkDefaultFont',10,'bold'),width=1)
        self.heading.grid(row=0,column=0,columnspan=3,sticky='ew')
        self.choices=ttk.Combobox(frame,state='readonly',width=23)
        self.choices.grid(row=1,column=0,sticky='ew',pady=(5,2))
        self.inspect=ttk.Button(frame,text='Kiểm tra video' if vi else 'Check video',command=self.probe)
        self.inspect.grid(row=1,column=1,padx=(12,0))
        self.choices.bind('<<ComboboxSelected>>',self.describe)
        self.open=ttk.Button(frame,text='Mở YouTube' if vi else 'Open YouTube',command=self.open_site)
        self.open.grid(row=1,column=2)
        self.hint=ttk.Label(frame,style='Panel.TLabel',wraplength=590,foreground=app.c['muted'])
        self.hint.grid(row=2,column=0,columnspan=3,sticky='w',pady=(3,0))
        source.trace_add('write',self.refresh)
        self.refresh()

    def fill(self,heights):
        self.values=[0,*heights]
        labels=['Tự động · Tốt nhất' if self.vi else 'Auto · Best available']
        for h in self.values[1:]:
            label=('Tối đa ' if self.vi else 'Up to ')+str(h)+'p'
            if self.info:
                from .app import human
                item=next((v for v in self.info.variants if v.height<=h),None)
                if item and item.size:
                    label+='  ·  ≈ '+human(item.size)
            labels.append(label)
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
        self.info=None
        self.blocker=None
        self.heading.configure(text='Chất lượng video' if self.vi else 'Video quality')
        self.inspect.configure(text='Kiểm tra video' if self.vi else 'Check video')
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
        self.hint.configure(text='Kiểm tra để xem tên, độ phân giải và dung lượng ước tính.' if self.vi else
                            'Check for title, resolution and estimated size.',foreground=self.app.c['muted'])

    def open_site(self):
        if self.key:
            webbrowser.open_new_tab('https://www.youtube.com/watch?v='+self.key)

    def show_blocker(self):
        self.hint.configure(text=diagnostic(self.blocker,self.app.lang),foreground=self.app.c['danger'])

    def describe(self,event=None):
        if self.info is None or self.lookup is not None:
            return
        variant=next((v for v in self.info.variants if not self.height or v.height<=self.height),None)
        self.blocker=None if variant else video.LIMIT
        if not variant:
            self.show_blocker()
            return
        if self.vi:
            kind='Ghép hình và tiếng' if variant.separate else 'Có sẵn âm thanh'
            size='Chưa rõ dung lượng'
        else:
            kind='Merge video and audio' if variant.separate else 'Includes audio'
            size='Unknown size'
        if variant.size:
            from .app import human
            size='≈ '+human(variant.size)
        self.hint.configure(text=f'{variant.height}p   ·   {size}   ·   {kind}',
                            foreground=self.app.c['primary'])

    def present(self,result):
        self.info=None
        self.blocker=None
        if isinstance(result,Exception):
            previous=self.height
            self.fill(reversed(video.HEIGHTS))
            self.choices.current(self.values.index(previous))
            self.blocker=str(result)
            self.heading.configure(text='Chưa thể tải video' if self.vi else 'Video unavailable')
            self.inspect.configure(text='Thử lại' if self.vi else 'Retry')
            self.show_blocker()
            return
        self.info=result
        prev=self.height
        # Some catalogue entries have a nonstandard height. Keep standard ceilings.
        heights=list(dict.fromkeys(next(h for h in video.HEIGHTS if h>=v.height) for v in result.variants))
        allowed=[h for h in heights if not prev or h<=prev]
        self.fill(heights if allowed else [prev,*heights])
        if prev:
            self.choices.current(self.values.index(allowed[0] if allowed else prev))
        self.heading.configure(text=result.title[:57]+('…' if len(result.title)>57 else ''))
        self.inspect.configure(text='Kiểm tra lại' if self.vi else 'Check again')
        self.suggest(result.title)
        self.describe()

    def probe(self):
        if not self.key or self.lookup is not None:
            return
        key=self.key
        self.heading.configure(text='Đang kiểm tra YouTube…' if self.vi else 'Checking YouTube…')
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
            self.present(result)
        Thread(target=check,daemon=True).start()
        done()
