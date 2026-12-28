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
                app.buttons['monitor'].invoke()
                root.update()
                self.assertIn(item, app.monitors)
                self.assertFalse(app.modal_open())
                app.search.set('not-a-match')
                app.refresh()
                self.assertIsNone(app.selected)
                self.assertIn(item, app.monitors)
                app.toggle_theme()
                app.toggle_language()
                root.update()
                self.assertEqual(app.monitors[item].action.cget('text'), 'Resume')
                app.monitors[item].destroy()
                self.assertNotIn(item, app.monitors)
                self.assertEqual(engine.list()[0]['state'], 'paused')
            finally:
                root.destroy()
                engine.close()
