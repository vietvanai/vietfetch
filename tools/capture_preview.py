"""Capture Linux desktop preview with local, authorized test fixtures only."""
import sys, tempfile, time, threading, tkinter as tk
from pathlib import Path
from PIL import ImageGrab
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))
from flowdown.app import App
from flowdown.engine import Engine
from test_engine import Server,SHA
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp);server=Server(); thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();engine=Engine(p/'library');root=tk.Tk()
    url=f'http://127.0.0.1:{server.server_port}/file'
    try:
        completed=engine.add(url,p/'Sample_Archive.zip',expected_hash=SHA)
        end=time.monotonic()+10
        while time.monotonic()<end and engine.list()[0]['state']!='completed':time.sleep(.02)
        assert engine.list()[0]['state']=='completed'
        paused=engine.add(url,p/'Reference_Guide.pdf',start=False)
        scheduled=engine.add(url,p/'Project_Assets.zip',start=False);engine.schedule(scheduled,time.time()+3600)
        engine.configure(2*1024*1024,2);engine.set_queue(completed,'Work',1);engine.set_queue(paused,'Personal',-1);engine.set_queue(scheduled,'Work',0)
        app=App(root,engine,'vi','light');app.selected=completed;app.refresh();root.update();time.sleep(.2);root.update()
        def capture(name):
            x,y=root.winfo_rootx(),root.winfo_rooty();w,h=root.winfo_width(),root.winfo_height();ImageGrab.grab(bbox=(x,y,x+w,y+h)).save(ROOT/'docs/qa'/name)
        capture('vietfetch_v05_light.png');app.settings_dialog();root.update();time.sleep(.15);root.update();capture('vietfetch_v05_settings_vi.png');next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel)).destroy();app.toggle_theme();app.toggle_language();root.update();time.sleep(.15);root.update();capture('vietfetch_v05_dark_en.png');app.selected=completed;app.refresh();app.queue_dialog();root.update();time.sleep(.15);root.update();capture('vietfetch_v05_queue_en.png')
    finally:
        root.destroy();engine.close();server.shutdown();server.server_close();thread.join()
