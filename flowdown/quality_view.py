"""Non-blocking format lookup. Only the height ceiling is kept with a task."""
from queue import SimpleQueue, Empty
from threading import Thread, BoundedSemaphore
from time import monotonic
import webbrowser
from tkinter import ttk

from . import video
from .video_compare import compare, rows_for
from .messages import diagnostic
from .engine import DownloadError


_slots=BoundedSemaphore(2)


class Quality:
    def __init__(self,app,parent,source,options,balance,suggest):
        self.app,self.source,self.options,self.balance=app,source,options,balance
        self.suggest=suggest
        self.start=None
        self.require_check=False
        self.blocker=None
        self.info=None
        self.key=None
        self.lookup=None
        self.timer=None
        self.vi=vi=app.lang=='vi'
        frame=self.panel=ttk.Frame(parent,style='Panel.TFrame',padding=(12,8))
        frame.columnconfigure(0,weight=1)
        self.heading=ttk.Label(frame,style='Panel.TLabel',font=('TkDefaultFont',10,'bold'),width=1)
        self.heading.grid(row=0,column=0,columnspan=2,sticky='ew')
        self.compare=ttk.Button(frame,text='So sánh' if vi else 'Compare',command=lambda:compare(self))
        self.compare.grid(row=0,column=2,sticky='e',pady=(0,6))
        self.compare.grid_remove()
        self.choices=ttk.Combobox(frame,state='readonly',width=23)
        self.choices.grid(row=1,column=0,sticky='ew',pady=(5,2))
        self.inspect=ttk.Button(frame,text='Kiểm tra video' if vi else 'Check video',command=self.toggle_check)
        self.inspect.grid(row=1,column=1,padx=(8,6))
        self.choices.bind('<<ComboboxSelected>>',self.describe)
        self.open=ttk.Button(frame,text='Mở YouTube' if vi else 'Open YouTube',command=self.open_site)
        self.open.grid(row=1,column=2)
        self.hint=ttk.Label(frame,style='Panel.TLabel',wraplength=590,foreground=app.c['muted'])
        self.hint.grid(row=2,column=0,columnspan=3,sticky='w',pady=(3,0))
        frame.bind('<Destroy>',self.discard)
        source.trace_add('write',self.refresh)
        self.refresh()

    def discard(self,event=None):
        self.lookup=None
        if self.timer is not None:
            self.panel.after_cancel(self.timer)
            self.timer=None

    def toggle_check(self):
        if self.lookup is not None:
            self.discard()
            self.inspect.configure(text='Kiểm tra lại' if self.vi else 'Check again')
            if self.info:
                self.present(self.info)
            elif self.blocker:
                self.present(DownloadError(self.blocker))
            else:
                self.heading.configure(text='Chất lượng video' if self.vi else 'Video quality')
                self.hint.configure(text='Đã dừng chờ kết quả kiểm tra.' if self.vi else 'Stopped waiting for results.')
            self.controls()
        else:
            self.probe()

    def controls(self):
        busy=self.lookup is not None
        if self.start is not None:
            needs_result = self.require_check and not self.info
            self.start.configure(state='disabled' if self.key and (busy or self.blocker or needs_result) else 'normal')
        self.choices.configure(state='disabled' if busy or (self.blocker and not self.info) else 'readonly')
        if self.info and not busy:
            self.compare.grid()
        else:
            self.compare.grid_remove()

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
        self.discard()
        self.info=None
        self.blocker=None
        self.controls()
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
        self.controls()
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
        if not isinstance(result,Exception) and not rows_for(result):
            result=DownloadError(video.UNAVAILABLE)
        if isinstance(result,Exception):
            previous=self.height
            self.fill(reversed(video.HEIGHTS))
            self.choices.current(self.values.index(previous))
            self.blocker=str(result)
            self.controls()
            title=('Cần xác minh trên YouTube' if self.vi else 'YouTube verification required') if self.blocker==video.SIGN_IN else (
                'Chưa thể tải video' if self.vi else 'Video unavailable')
            self.heading.configure(text=title)
            self.inspect.configure(text='Thử lại' if self.vi else 'Retry')
            self.show_blocker()
            return
        self.info=result
        prev=self.height
        # Some catalogue entries have a nonstandard height. Keep standard ceilings.
        heights=list(rows_for(result))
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
        if not _slots.acquire(blocking=False):
            self.hint.configure(text='Đang xử lý yêu cầu trước. Hãy thử lại sau.' if self.vi else
                                'Previous checks are still running. Try again shortly.')
            return
        self.heading.configure(text='Đang kiểm tra YouTube…' if self.vi else 'Checking YouTube…')
        reply=self.lookup=SimpleQueue()
        deadline=monotonic()+50
        self.inspect.configure(text='Dừng chờ' if self.vi else 'Stop waiting')
        self.controls()
        self.hint.configure(text='Đang tìm chất lượng có sẵn…' if self.vi else 'Checking available formats…',
                            foreground=self.app.c['muted'])
        def check():
            try:
                reply.put(video.inspect_video(key))
            except DownloadError as e:
                reply.put(e)
            except Exception:
                reply.put(DownloadError(video.UNAVAILABLE))
            finally:
                _slots.release()
        def done():
            if reply is not self.lookup:
                return
            self.timer=None
            try:
                result=reply.get_nowait()
            except Empty:
                if monotonic()<deadline:
                    self.timer=self.panel.after(150,done)
                    return
                result=DownloadError(video.NETWORK)
            self.lookup=None
            self.inspect.configure(state='normal')
            self.present(result)
        try:
            Thread(target=check,daemon=True).start()
        except RuntimeError:
            _slots.release()
            reply.put(DownloadError(video.UNAVAILABLE))
        done()
