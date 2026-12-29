import gc
import io
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from flowdown.app import App
from flowdown.engine import Engine
from flowdown.transfer_view import parts_for, percent, TransferWindow


class TransferTests(unittest.TestCase):
    def test_single_and_unknown_size(self):
        row = dict(state='downloading', mode='single', total=None, downloaded=200)
        self.assertEqual(parts_for(row), ((200, None),))
        self.assertIsNone(percent(200, None))
        self.assertEqual(percent(0, 0, True), 100)
        self.assertEqual(percent(2, 8), 25)
        row['state'] = 'paused'
        self.assertFalse(parts_for(row))

    def test_monitor_actions_follow_original_id(self):
        app = Mock(selected='another')
        app.closing = False
        app.action.side_effect = lambda fn: fn()
        window = Mock(app=app, download_id='original')
        app.current = {'original':dict(state='downloading')}
        TransferWindow.run_action(window)
        app.engine.pause.assert_called_once_with('original')
        app.current['original'].update(state='paused', mode='ranged', scheduled_at=None)
        app.resume.side_effect = lambda *args: App.resume(app, *args)
        TransferWindow.run_action(window)
        app.engine.resume.assert_called_once_with('original')
        app.current['original']['state'] = 'completed'
        TransferWindow.run_action(window)
        app.show_folder.assert_called_once_with('original')

    def test_sampling_and_session_reset(self):
        from flowdown.dashboard import Rates
        rates = Rates()
        row = dict(mode='ranged', worker_bytes=(), started=1)
        rates.sample(row, 0)
        row.update(worker_bytes=(100, 50))
        rates.sample(row, .5)
        self.assertEqual(rates.workers, (200, 100))
        rates.sample(row, 1)
        self.assertEqual(rates.history[-1][1], 0)
        row.update(started=2, mode='single', downloaded=120)
        rates.sample(row, 2)
        self.assertFalse(rates.history)
        row.update(downloaded=320)
        rates.sample(row, 3)
        self.assertEqual(rates.workers, (200,))

    def test_registration_is_read_only(self):
        import json, sys
        from flowdown.integration import registration, HOST
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'manifest.json'
            with patch('flowdown.integration.location', return_value=path):
                self.assertEqual(registration('Firefox'), 'missing')
                path.write_text(json.dumps(dict(name=HOST, type='stdio', path=sys.executable,
                                               allowed_extensions=['handoff@vietfetch.local'])))
                self.assertEqual(registration('Firefox'), 'registered')
                self.assertEqual(registration('Chrome'), 'invalid')
                path.write_text('{')
                self.assertEqual(registration('Firefox'), 'invalid')

    def test_monitor_reuse(self):
        app = Mock()
        app.closing = False
        app.current = {'x': {}}
        app.monitors = {}
        with patch('flowdown.app.TransferWindow') as window:
            App.open_monitor(app, 'x')
            App.open_monitor(app, 'x')
            window.assert_called_once()
            self.assertEqual(window.return_value.lift.call_count, 2)

    def test_real_segment_workers_with_in_memory_http(self):
        data = bytes(range(251)) * 1001
        url = 'https://example.org/demo.bin'
        def respond(source, headers):
            start, end = map(int, headers['Range'][6:].split('-'))
            response = io.BytesIO(data[start:end+1])
            response.status = 206
            response.geturl = lambda: source
            response.headers = {'Content-Range':f'bytes {start}-{end}/{len(data)}',
                                'Content-Length':str(end-start+1), 'ETag':'"sample"'}
            return response

        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(Path(folder))
            try:
                path = Path(folder) / 'demo.bin'
                item = engine.add(url, path, connections=4, start=False)
                snapshots = []
                original = engine._update_progress
                def record(*args):
                    original(*args)
                    snapshots.append(engine.list()[0])
                with patch('flowdown.engine.open_http', side_effect=respond), \
                     patch.object(engine, '_update_progress', side_effect=record):
                    engine._download(item, engine._get(item), url, threading.Event(),
                                     engine._workdir(engine._get(item)))
                self.assertEqual(path.read_bytes(), data)
                self.assertGreaterEqual(len(snapshots), 5)
                self.assertEqual(snapshots[0]['downloaded'], 0)
                for row in snapshots:
                    self.assertEqual(sum(row['worker_bytes']), row['downloaded'])
                    parts = parts_for(row)
                    self.assertEqual(len(parts), 4)
                    self.assertEqual(sum(done for done, size in parts), row['downloaded'])
                    self.assertEqual(sum(size for done, size in parts), len(data))
                self.assertTrue(all(done == size for done, size in parts_for(snapshots[-1])))
            finally:
                engine.close()

    def test_native_toolbar_and_window(self):
        # Collect Tk cycles on the main thread before the next test starts workers.
        self.addCleanup(gc.collect)
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            if 'display' in str(exc).lower():
                self.skipTest('A graphical display is required')
            raise
        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(Path(folder))
            try:
                item = engine.add('https://example.org/demo.bin', Path(folder)/'demo.bin', start=False)
                app = App(root, engine)
                app.selected = item
                app.refresh()
                root.update()
                self.assertEqual(len(app.buttons), 8)
                from flowdown.dashboard import choose_columns
                from tkinter import ttk
                win = choose_columns(app)
                root.update()
                def walk(widget):
                    for child in widget.winfo_children():
                        yield child
                        yield from walk(child)
                controls = list(walk(win))
                next(x for x in controls if isinstance(x,ttk.Checkbutton) and x['text']==app.t('progress')).invoke()
                apply = next(x for x in controls if isinstance(x,ttk.Button) and x['text'] in ('Áp dụng','Apply'))
                self.assertTrue(apply.winfo_ismapped())
                self.assertGreaterEqual(apply.winfo_height(),apply.winfo_reqheight())
                self.assertLessEqual(apply.winfo_rooty()+apply.winfo_height(),win.winfo_rooty()+win.winfo_height())
                apply.invoke()
                root.update()
                self.assertNotIn('progress', app.tree['displaycolumns'])
                app.types['video'].invoke()
                self.assertFalse(app.tree.get_children())
                app.types['video'].invoke()
                app.tree.selection_set(item)
                root.update()
                app.buttons['monitor'].invoke()
                root.update()
                self.assertIn(item, app.monitors)
                self.assertFalse(app.modal_open())
                app.search.set('not-a-match')
                app.refresh()
                self.assertIsNone(app.selected)
                self.assertIn(item, app.monitors)
                previous = app.bars
                previous.schedule()
                app.toggle_theme()
                self.assertIsNone(previous.pending)
                app.toggle_language()
                root.update()
                self.assertEqual(app.monitors[item].action.cget('text'), 'Resume')
                app.monitors[item].destroy()
                self.assertNotIn(item, app.monitors)
                self.assertEqual(engine.list()[0]['state'], 'paused')
            finally:
                root.destroy()
                engine.close()
