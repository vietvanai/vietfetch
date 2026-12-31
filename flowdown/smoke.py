"""Isolated executable smoke test: never opens the user's real library."""
import json
import os
import platform
import tempfile
import time
import sys
from pathlib import Path
from . import __version__


def check_youtube(folder, ffmpeg):
    """Explicit packaging test only. Never import login state or keep the video."""
    from . import video
    from .engine import DownloadError
    from hashlib import sha256
    import subprocess
    import threading
    from importlib import import_module
    key='jNQXAC9IVRw'  # Short spoken test clip also used by browser acceptance
    report=dict(id=key,status='unverified',ceiling=720,full_decode=False,bytes=0)
    try:
        report['extractor']=import_module('yt_dlp.version').__version__
        with tempfile.TemporaryDirectory(dir=folder) as work:
            def progress(n,total):
                report['received']=n
            path=video.download(key,Path(work),progress,threading.Event(),720)
            report['bytes']=path.stat().st_size
            subprocess.run([ffmpeg,'-nostdin','-v','error','-xerror','-abort_on','empty_output_stream',
                            '-protocol_whitelist','file','-format_whitelist','mov','-i',str(path),
                            '-map','0:V:0','-map','0:a:0','-f','null','-'],capture_output=True,
                           timeout=45,check=True)
            with path.open('rb') as f:
                digest=sha256()
                for chunk in iter(lambda:f.read(1024*1024),b''):
                    digest.update(chunk)
            report.update(full_decode=True,sha256=digest.hexdigest(),status='verified')
    except DownloadError as exc:
        report['status']={video.SIGN_IN:'sign_in',video.REFUSED:'refused',
            video.PROTECTED:'protected',video.PRIVATE:'restricted',video.GONE:'gone',
            video.NETWORK:'network',video.VERIFY:'invalid_media',video.LIMIT:'limit',
            video.MISSING:'missing_support',video.MERGE_FAILED:'merge_failed',
            video.UNAVAILABLE:'unavailable'}.get(str(exc),'unverified')
    except ImportError:
        report['status']='missing_support'
    except subprocess.SubprocessError:
        report['status']='decode_failed'
    except OSError:
        report['status']='io_error'
    return report


def run(report):
    import tkinter as tk
    from .app import App
    from .engine import Engine
    report = Path(report).expanduser().absolute()
    result = {'version': __version__, 'platform': platform.platform(),
              'architecture': platform.machine(), 'ok': False}
    root = engine = None
    try:
        with tempfile.TemporaryDirectory(prefix='vietfetch-smoke-') as tmp:
            folder = Path(tmp)
            try:
                root = tk.Tk()
                engine = Engine(folder/'library')
                app = App(root, engine, 'en', 'light')
                item = engine.add('https://example.invalid/smoke.bin', folder/'smoke.bin', start=False)
                app.refresh(); root.update()
                if engine._get(item)['state'] != 'paused' or len(app.tree.get_children()) != 1:
                    raise RuntimeError('Local library / desktop list failed.')
                app.toggle_theme(); root.update()
                app.toggle_language(); root.update()
                if app.window_icon.width() != 64 or app.brand_image.width() != 168:
                    raise RuntimeError('Packaged icon or logo missing.')
                if app.theme != 'dark' or app.lang != 'vi':
                    raise RuntimeError('Theme or language switch failed.')
                checks = ['tk_window', 'sqlite_isolated', 'paused_record', 'brand_assets', 'theme', 'locale']
                with engine.lock:
                    source = engine.urls.pop(item)
                    engine._set(item, state='needs_link')
                app.refresh()
                review = app.relink_dialog(initial=source)
                root.update()
                review.primary.invoke()
                if (review.restored != (item,) or engine._get(item)['state'] != 'paused'
                        or engine.urls.get(item) != source or item in engine.workers):
                    raise RuntimeError('Link restore failed.')
                review.primary.invoke()
                root.update()
                checks.append('offline_relink_ui')
                if os.environ.get('VF_PACKAGE_NETWORK_TEST')=='1':
                    from .integration import components
                    from tkinter import ttk
                    for browser in ('Chrome','Edge','Brave','Firefox'):
                        components(browser)
                    checks.append('browser_components')
                    from .video import runtime
                    from importlib import import_module
                    with import_module('yt_dlp').YoutubeDL({'quiet':True,'js_runtimes':runtime()}) as client:
                        if not client.get_info_extractor('Youtube'):
                            raise RuntimeError('Missing YouTube support')
                    import_module('yt_dlp_ejs')
                    checks.append('youtube_module')
                    import subprocess
                    from .video import converter
                    ffmpeg=converter()
                    if not ffmpeg:
                        raise RuntimeError('Missing FFmpeg')
                    subprocess.run([ffmpeg,'-v','error','-f','lavfi','-i','color=size=96x64:rate=10',
                                    '-f','lavfi','-i','anullsrc','-t','0.3','-c:v','mpeg4','-c:a','aac',
                                    str(folder/'mux.mp4')],timeout=15,check=True,capture_output=True)
                    subprocess.run([ffmpeg,'-v','error','-i',str(folder/'mux.mp4'),'-map','0:v:0',
                                    '-map','0:a:0','-f','null','-'],timeout=15,check=True,capture_output=True)
                    from .video import process_media
                    import threading
                    process_media(ffmpeg,folder/'mux.mp4',threading.Event())
                    checks.extend(['ffmpeg_video_and_audio','verified_mp4_tracks'])
                    target = folder/'pip.json'
                    win = app.add_dialog(initial_url='https://pypi.org/pypi/pip/24.0/json')
                    widgets = win.winfo_children()[0].winfo_children()
                    dest = [w for w in widgets if isinstance(w,ttk.Entry)][1]
                    dest.delete(0,'end')
                    dest.insert(0,str(target))
                    def descendants(parent):
                        for child in parent.winfo_children():
                            yield child
                            yield from descendants(child)
                    next(w for w in descendants(win) if isinstance(w,ttk.Button) and w.cget('text')==app.t('start')).invoke()
                    deadline = time.monotonic()+50
                    while time.monotonic()<deadline:
                        root.update()
                        rows = [row for row in engine.list() if row['name']=='pip.json']
                        if rows and rows[0]['state'] in ('error','needs_link','completed'):
                            break
                        time.sleep(.05)
                    if not rows or rows[0]['state']!='completed':
                        result['detail'] = rows[0]['error'] if rows else 'Task not created'
                        raise RuntimeError('HTTPS download failed')
                    if json.loads(target.read_bytes())['info']['version']!='24.0':
                        raise ValueError('Incorrect payload')
                    checks.append('https_ui_download')
                    if os.environ.get('VF_LIVE_PACKAGE')=='1':
                        result['youtube']=check_youtube(folder,ffmpeg)
                    for window in list(app.monitors.values()):
                        window.destroy()
                    if app.toast:
                        app.toast.destroy()
                if sys.platform in ('win32', 'darwin'):
                    # The real platform backend must create an icon before hiding the app.
                    def fail_tray():
                        raise RuntimeError('Native tray startup failed.')

                    app._tray_failed = fail_tray
                    app.hide_to_tray()
                    deadline = time.monotonic() + 3
                    while not app.tray_ready and time.monotonic() < deadline:
                        root.update()
                        time.sleep(0.025)
                    if not app.tray_ready or root.state() != 'withdrawn':
                        raise RuntimeError('Native tray could not hide the app.')
                    app.tray.request_show()
                    app._poll_tray()
                    root.update()
                    if root.state() == 'withdrawn':
                        raise RuntimeError('Native tray could not restore the app.')
                    checks.append('tray_hide_restore')
                result.update(ok=True, checks=checks)
            finally:
                try:
                    if root is not None: root.destroy()
                finally:
                    if engine is not None: engine.close()
    except Exception as exc:
        # Do not disclose paths or private configuration in the report.
        result.update(ok=False, error_type=type(exc).__name__)
    # Exclusive create: no overwrite of arbitrary files, no write to app library.
    with report.open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2); f.write('\n')
    return 0 if result['ok'] else 1
