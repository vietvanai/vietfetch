"""Opt-in Linux/Xvfb real Chromium smoke test, all browser data and HTTP fixtures local.
Requires Playwright Python, system Chromium and Pillow for screenshots.
Never runs against the user's browser profile or installed native hosts.
"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk
from PIL import ImageGrab
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))
from flowdown.app import App
from flowdown.engine import Engine
from tools.register_browser import extension_id, HOST
from test_engine import Server, SHA, DATA
from test_ui import descendants

QA=ROOT/'docs/qa'

def wait_gui(root,predicate,seconds=10):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        root.update()
        if predicate():return
        time.sleep(.025)
    raise AssertionError('GUI timeout')


def button(win,name):
    return next(x for x in descendants(win) if isinstance(x,ttk.Button) and x.cget('text')==name)


def window(root):
    return next(x for x in root.winfo_children() if isinstance(x,tk.Toplevel))


def screenshot(win,name):
    win.update_idletasks();win.update();win.lift();win.update();time.sleep(.15);win.update()
    x,y=win.winfo_rootx(),win.winfo_rooty();w,h=win.winfo_width(),win.winfo_height()
    ImageGrab.grab(bbox=(x,y,x+w,y+h)).save(QA/name)


def main():
    chromium=shutil.which('chromium')
    if not chromium:raise SystemExit('System Chromium required')
    if sys.platform!='linux' or not os.environ.get('DISPLAY'):raise SystemExit('Run on an isolated Linux/Xvfb display')
    with tempfile.TemporaryDirectory(prefix='vf-browser-qa-') as tmp:
        p=Path(tmp);home=p/'home';home.mkdir();data=p/'data';config=p/'config';lib=data/'FlowDown';env=dict(os.environ,HOME=str(home),XDG_DATA_HOME=str(data),XDG_CONFIG_HOME=str(config))
        # Actual registration against a disposable browser home only.
        cmd=[sys.executable,str(ROOT/'tools/register_browser.py'),'chromium','--apply']
        subprocess.run(cmd,env=env,check=True,capture_output=True,timeout=10)
        # Chromium can resolve per-user hosts relative to the explicit user-data-dir.
        profile_hosts=p/'profile'/'NativeMessagingHosts';profile_hosts.mkdir(parents=True)
        shutil.copyfile(config/'chromium'/'NativeMessagingHosts'/(HOST+'.json'),profile_hosts/(HOST+'.json'))
        server=Server();thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        root=tk.Tk();engine=Engine(lib);app=App(root,engine,'en','light');root.update()
        extension=str(ROOT/'browser/chromium');ext_id=extension_id('chromium');url=f'http://127.0.0.1:{server.server_port}/file'
        try:
            with sync_playwright() as pw:
                # no-sandbox is for the isolated container only; not an installation requirement.
                with_args=['--disable-extensions-except='+extension,'--load-extension='+extension,'--disable-background-networking','--disable-sync','--no-first-run','--no-default-browser-check','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost']
                context=pw.chromium.launch_persistent_context(str(p/'profile'),executable_path=chromium,headless=False,env=env,args=with_args,ignore_default_args=['--disable-extensions'],timeout=15000,viewport={'width':800,'height':760})
                try:
                    page=context.new_page();page.goto('chrome-extension://'+ext_id+'/popup.html');page.set_default_timeout(5000)
                    expect(page.locator('h1')).to_have_text('VietFetch')
                    page.get_by_role('button',name='Check connection').click();expect(page.locator('#status')).to_contain_text('Open VietFetch')
                    print('PASS 01: browser extension loaded; disabled desktop rejected ping',flush=True)
                    app.browser_button.invoke();root.update();w=window(root);button(w,'Enable handoff').invoke();root.update();screenshot(w,'vietfetch_v06_browser_settings_en.png');button(w,'Close').invoke();root.update()
                    page.get_by_role('button',name='Check connection').click();expect(page.locator('#status')).to_have_text('Connected. You can send a link.')
                    print('PASS 02: real Chromium native host connected after opt-in',flush=True)
                    page.locator('#url').fill('file:///etc/passwd');page.get_by_role('button',name='Review in VietFetch').click();expect(page.locator('#status')).to_contain_text('direct HTTP(S)')
                    print('PASS 03: popup blocked unsupported scheme',flush=True)
                    page.locator('#url').fill(url);page.get_by_role('button',name='Review in VietFetch').click();expect(page.locator('#status')).to_contain_text('Link received.')
                    page.locator('body').screenshot(path=str(QA/'vietfetch_v06_extension_light.png'))
                    wait_gui(root,lambda:any(isinstance(x,tk.Toplevel) and x.title()=='Review browser link' for x in root.winfo_children()))
                    assert not engine.list() and not server.requested
                    w=window(root);screenshot(w,'vietfetch_v06_review_en.png');button(w,'Cancel').invoke();root.update();assert not engine.list()
                    print('PASS 04: browser offer requires explicit desktop confirmation; cancellation makes no HTTP request',flush=True)
                    page.locator('#url').fill(url);page.get_by_role('button',name='Review in VietFetch').click();expect(page.locator('#status')).to_contain_text('Link received.')
                    wait_gui(root,lambda:any(isinstance(x,tk.Toplevel) and x.title()=='Review browser link' for x in root.winfo_children()))
                    w=window(root);entries=[x for x in descendants(w) if isinstance(x,ttk.Entry)];assert entries[0].get()==url and entries[1].get()==''
                    target=p/'verified.bin';entries[1].insert(0,str(target));entries[2].insert(0,SHA);button(w,'Add and download').invoke()
                    wait_gui(root,lambda:bool(engine.list()) and engine.list()[0]['state']=='completed')
                    assert target.read_bytes()==DATA and hashlib.sha256(target.read_bytes()).hexdigest()==SHA
                    print('PASS 05: Chromium-to-desktop confirmed transfer produced exact fixture SHA-256',flush=True)
                    app.selected=engine.list()[0]['id'];app.refresh();screenshot(root,'vietfetch_v06_desktop_light.png')
                    app.toggle_theme();root.update();screenshot(root,'vietfetch_v06_desktop_dark.png')
                    page.emulate_media(color_scheme='dark');page.get_by_role('button',name='Check connection').click();expect(page.locator('#status')).to_contain_text('Connected.');page.locator('body').screenshot(path=str(QA/'vietfetch_v06_extension_dark.png'))
                    app.browser_button.invoke();root.update();w=window(root);button(w,'Disable handoff').invoke();root.update();button(w,'Close').invoke();root.update()
                    page.get_by_role('button',name='Check connection').click();expect(page.locator('#status')).to_contain_text('Open VietFetch')
                    print('PASS 06: disabling handoff invalidates session immediately',flush=True)
                finally:context.close()
        finally:
            root.destroy();engine.close();server.shutdown();server.server_close();thread.join()
        # Cleanup registration on the isolated home; no user configuration touched.
        subprocess.run(cmd+['--remove'],env=env,check=True,capture_output=True,timeout=10)
    print('6/6 real-browser smoke checks passed (Chromium Linux; not Windows/macOS).',flush=True)

if __name__=='__main__':main()
