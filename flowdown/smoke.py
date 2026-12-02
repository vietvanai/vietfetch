"""Isolated executable smoke test: never opens the user's real library."""
import json
import platform
import tempfile
import time
import sys
from pathlib import Path
from . import __version__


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
