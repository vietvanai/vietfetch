"""Capture actual desktop UI on an isolated Linux/Xvfb display; no real account data."""
import sys,tempfile,time,tkinter as tk
from pathlib import Path
from tkinter import ttk
from PIL import ImageGrab
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from flowdown.app import App
from flowdown.engine import Engine
from flowdown.browser_bridge import forward

def descendants(w):
    for c in w.winfo_children():
        yield c
        yield from descendants(c)
def button(w,name):return next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')==name)
def capture(w,name):
    w.lift();w.update();time.sleep(.15);w.update()
    x,y=w.winfo_rootx(),w.winfo_rooty();width,height=w.winfo_width(),w.winfo_height()
    ImageGrab.grab(bbox=(x,y,x+width,y+height)).save(ROOT/'docs/qa'/name)
with tempfile.TemporaryDirectory() as d:
    root=tk.Tk();engine=Engine(Path(d)/'library');app=App(root,engine,'vi','light');root.update()
    try:
        capture(root,'vietfetch_v06_desktop_vi.png');app.browser_button.invoke();root.update();w=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel))
        button(w,'Bật tiếp nhận').invoke();root.update();capture(w,'vietfetch_v06_browser_settings_vi.png');button(w,'Đóng').invoke()
        assert forward(engine.data_dir,{'v':1,'action':'offer','url':'https://example.org/authorized-demo.zip'})['code']=='queued'
        end=time.monotonic()+5
        while time.monotonic()<end:
            root.update();wins=[x for x in root.winfo_children() if isinstance(x,tk.Toplevel)]
            if wins:break
            time.sleep(.03)
        assert wins and not engine.list()
        capture(wins[0],'vietfetch_v06_review_vi.png');button(wins[0],'Hủy').invoke()
        app.toggle_theme();root.update();app.browser_button.invoke();root.update();w=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel));capture(w,'vietfetch_v06_browser_settings_dark_vi.png');button(w,'Đóng').invoke()
    finally:root.destroy();engine.close()
