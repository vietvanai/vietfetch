"""Launch only the installed sibling, never a path or arguments from a link."""
from pathlib import Path
import os
import sqlite3
import subprocess
import sys
import time

from .browser_bridge import forward, request
from .engine import DownloadError


def enabled(data):
    try:
        uri=(Path(data)/'library.sqlite3').resolve().as_uri()+'?mode=ro'
        db=sqlite3.connect(uri,uri=True,timeout=.25)
        try:
            options=dict(db.execute("SELECT key,value FROM settings WHERE key IN ('browser_start','browser_wake')"))
            return options.get('browser_start')==1 and options.get('browser_wake')==1
        finally:
            db.close()
    except (sqlite3.Error,ValueError,OSError):
        return False


def app_path():
    root=Path(sys.executable).resolve().parents[1]
    return root/('VietFetch/VietFetch.exe' if sys.platform=='win32' else 'VietFetch.app/Contents/MacOS/VietFetch')


def start_if_needed(data,message):
    if not getattr(sys,'frozen',False) or sys.platform not in ('win32','darwin'):
        return
    try:
        valid=request(message)
    except (DownloadError,ValueError,TypeError):
        return
    if valid['action'] not in ('offer','capture','offer_many','video_info') or not enabled(data):
        return
    ping={'v':1,'action':'ping'}
    if forward(data,ping)['code']!='unavailable':
        return
    app=app_path()
    if app.is_symlink() or not app.is_file():
        return
    try:
        subprocess.Popen([str(app),'--browser-wake'],cwd=str(app.parent),
                         env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT='1'),
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                         close_fds=True,start_new_session=os.name!='nt',
                         creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except OSError:
        return
    deadline=time.monotonic()+12
    while time.monotonic()<deadline:
        if forward(data,ping)['code']=='ready':
            break
        time.sleep(.2)
