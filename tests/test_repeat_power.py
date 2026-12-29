import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from flowdown.app import App
from flowdown.engine import Engine
from flowdown.power import FinishPlan, request_shutdown, shutdown_command
from flowdown.schedule import next_window
from test_engine import DATA, SHA, Server


class RepeatTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.e = Engine(self.root/'state')
        self.addCleanup(lambda: self.e.close())

    def test_weekly_window_skip_pause_and_cancel(self):
        key = self.e.add('https://example.org/item', self.root/'item', start=False)
        start = time.time()+3600
        week = 7*86400
        self.e.schedule(key,start,start+100,repeat_days=7)
        with self.e.lock:
            self.e._tick_schedule(start+week+101)
            row = self.e._get(key)
            self.assertEqual(row['scheduled_at'],start+2*week)
            self.assertEqual(row['stop_at'],start+2*week+100)
            self.e.pause(key)
            self.assertEqual(self.e._get(key)['repeat_days'],0)
        self.e.schedule(key,start,repeat_days=1)
        self.e.cancel_schedule(key)
        self.assertEqual(self.e._get(key)['repeat_days'],0)
        self.assertEqual(next_window(100,None,1,101),(86500,None))

    def test_overlap_and_restart(self):
        key = self.e.add('https://example.org/item',self.root/'item',start=False)
        start = time.time()+3600
        for days in (1,2,True):
            with self.assertRaises(ValueError):
                self.e.schedule(key,start,start+86401,repeat_days=days)
        self.e.schedule(key,start,repeat_days=7)
        self.e.close()
        self.e = Engine(self.root/'state')
        row = self.e._get(key)
        self.assertEqual((row['repeat_days'],row['state']),(7,'needs_link'))
        self.assertFalse(self.e.has_source(key))

    def test_real_download_creates_exactly_one_successor(self):
        server = Server()
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_port}/file'
        key = self.e.add(url,self.root/'sample.zip',expected_hash=SHA,start=False)
        self.e.edit_queue([key],priority=1,queue_name='daily')
        start = time.time()+.35
        self.e.schedule(key,start,start+100,repeat_days=1)
        deadline = time.monotonic()+8
        while len(self.e.list())<2 and time.monotonic()<deadline:
            time.sleep(.05)
        self.assertEqual(len(self.e.list()),2)
        new, old = self.e.list()
        self.assertEqual(old['state'],'completed')
        self.assertEqual(Path(old['target']).read_bytes(),DATA)
        self.assertNotEqual(new['target'],old['target'])
        self.assertTrue(new['name'].startswith('sample-'))
        self.assertEqual(new['state'],'scheduled')
        self.assertEqual(new['scheduled_at'],start+86400)
        self.assertEqual(new['stop_at'],start+86500)
        self.assertEqual((new['queue_name'],new['priority'],new['expected_hash']),('daily',1,SHA))
        self.assertTrue(self.e.has_source(new['id']))


class PowerTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(id='a',state='downloading',repeat_days=0,error=None)
        self.plan = FinishPlan([self.row])

    def test_safety_conditions(self):
        self.assertEqual(self.plan.check([],False),'cancel')
        for state in ('paused','error','needs_link','pausing'):
            self.assertEqual(self.plan.check([dict(self.row,state=state)],False),'cancel')
        self.assertEqual(self.plan.check([dict(self.row,repeat_days=1)],False),'cancel')
        self.assertEqual(self.plan.check([self.row,dict(self.row,id='b')],False),'cancel')
        self.assertEqual(self.plan.check([self.row],False),'wait')
        self.row.update(state='completed')
        self.assertEqual(self.plan.check([self.row],True),'wait')
        self.assertEqual(self.plan.check([self.row],False),'ready')

    @patch('flowdown.app.request_shutdown')
    def test_cancel_and_countdown(self, shutdown):
        app = Mock(finish_plan=self.plan)
        app.engine.lock = threading.Lock()
        app.engine.workers = {}
        app.engine.list.return_value = [dict(self.row,state='completed')]
        app.power_window.state.return_value = 'normal'
        app.root.grab_current.return_value = app.power_window
        app.cancel_shutdown.side_effect = lambda: App.cancel_shutdown(app)
        app.power_last = 99
        app.power_deadline = 101
        with patch('flowdown.app.time.monotonic',return_value=100):
            App.poll_shutdown(app)
            shutdown.assert_not_called()
        with patch('flowdown.app.time.monotonic',return_value=102):
            App.poll_shutdown(app)
            App.poll_shutdown(app)
            shutdown.assert_called_once()
        app.finish_plan = self.plan
        app.power_window = Mock()
        app.power_last = 105
        with patch('flowdown.app.time.monotonic',return_value=120):
            App.poll_shutdown(app)
        self.assertIsNone(app.finish_plan)
        shutdown.assert_called_once()

    @patch('flowdown.power.subprocess.run')
    def test_commands_only_with_mock(self, run):
        with patch.dict('os.environ',{'SystemRoot':'C:/Windows'}):
            self.assertNotIn('/f',shutdown_command('win32'))
            for platform in ('win32','darwin','linux'):
                with patch('flowdown.power.sys.platform',platform):
                    request_shutdown()
        self.assertEqual(run.call_count,3)
