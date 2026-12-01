"""Capture actual UI using isolated illustrative, non-network records."""
import sys, tempfile, tkinter as tk, time
from pathlib import Path
from PIL import ImageGrab
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from flowdown.app import App
from flowdown.engine import Engine

def capture(w,name):
    w.lift(); w.update(); time.sleep(.12); w.update()
    x,y=w.winfo_rootx(),w.winfo_rooty(); ImageGrab.grab(bbox=(x,y,x+w.winfo_width(),y+w.winfo_height())).save(ROOT/'docs/qa'/name)

with tempfile.TemporaryDirectory() as d:
    root=tk.Tk(); folder=Path(d); engine=Engine(folder/'library'); app=App(root,engine,'vi','light')
    try:
        for name,group in [('Reference_Guide.pdf','Work'),('Project_Assets.zip','Work'),('Illustrations.png','Work'),('Meeting_Audio.mp3','Personal')]:
            i=engine.add('https://example.invalid/'+name,folder/name,start=False);engine.set_queue(i,group,0)
        app.refresh();root.update(); app.group_combo.current(app.group_values.index('Work'));app.select_group();app.selected=next(r['id'] for r in engine.list() if r['name']=='Reference_Guide.pdf');app.refresh()
        capture(root,'vietfetch_v07_light_vi.png');app.group_action_dialog();root.update();w=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel));capture(w,'vietfetch_v07_group_vi.png');w.destroy()
        app.toggle_theme();app.toggle_language();root.update();app.category_combo.current(1);app.select_category();root.geometry('1000x650');root.update();capture(root,'vietfetch_v07_compact_dark_en.png');app.group_action_dialog();root.update();w=next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel));capture(w,'vietfetch_v07_group_dark_en.png');w.destroy()
        for widget in (app.category_combo,app.group_combo,app.group_action_button,*app.buttons.values()):
            assert widget.winfo_width()>1 and widget.winfo_height()>1 and widget.winfo_rootx()+widget.winfo_width()<=root.winfo_rootx()+root.winfo_width() and widget.winfo_rooty()+widget.winfo_height()<=root.winfo_rooty()+root.winfo_height(),str(widget)
    finally:root.destroy();engine.close()
