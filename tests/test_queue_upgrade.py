import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from flowdown.app import default_order
from flowdown.engine import DownloadError, Engine
from test_engine import DATA, SHA, Server


class QueueUpgrade(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.engine = Engine(self.root/'state')
        self.addCleanup(lambda: self.engine.close())
        self.ids = [self.engine.add('https://example.org/file',self.root/str(i),start=False)
                    for i in range(3)]

    def test_schedule_order_and_cancel(self):
        first = time.time()+3600
        ids = list(reversed(self.ids))
        self.engine.schedule_many(ids, first, first+900, gap_minutes=5)
        rows = default_order(self.engine.list(),'scheduled')
        self.assertEqual([r['id'] for r in rows],ids)
        self.assertEqual([r['scheduled_at'] for r in rows],[first,first+300,first+600])
        with self.engine.lock, patch.object(self.engine, '_dispatch'):
            self.engine._tick_schedule(first+1)
            self.assertEqual(self.engine._get(ids[0])['state'],'queued')
            self.assertEqual(self.engine._get(ids[1])['state'],'scheduled')
            self.engine.cancel_schedules(ids)
        self.assertTrue(all(r['state']=='paused' and r['scheduled_at'] is None for r in self.engine.list()))

    def test_no_partial_schedule(self):
        first = time.time()+3600
        for gap in (-1, 1441, 5):
            with self.assertRaises(ValueError):
                self.engine.schedule_many(self.ids,first,first+600,gap_minutes=gap)
        self.engine.urls.pop(self.ids[-1])
        with self.assertRaises(DownloadError):
            self.engine.schedule_many(self.ids,first)
        self.assertTrue(all(r['state']=='paused' for r in self.engine.list()))
        self.engine.schedule(self.ids[0],first)
        with self.assertRaises(DownloadError):
            self.engine.cancel_schedules(self.ids)
        self.assertEqual(self.engine._get(self.ids[0])['scheduled_at'],first)

    def test_bulk_fields_order_and_restart(self):
        e = self.engine
        a,b,c = self.ids
        e.set_queue(b,'Video',1)
        e.edit_queue([a,b],speed_limit=256*1024)
        self.assertEqual(default_order(e.list(),'queued')[0]['id'],b)
        for rate in (-1, 2**40+1, 1.5, True):
            with self.assertRaises(DownloadError):
                e.edit_queue([a,b],priority=-1,speed_limit=rate)
        with self.assertRaises(DownloadError):
            e.edit_queue([b,'missing'],priority=-1)
        e.close()
        self.engine = Engine(self.root/'state')
        row = self.engine._get(b)
        self.assertEqual((row['queue_name'],row['priority'],row['speed_limit']),('Video',1,256*1024))
        self.assertEqual(self.engine._get(c)['speed_limit'],0)

    def test_live_limits_on_single_and_segmented_http(self):
        server = Server()
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for endpoint in ('single','slow'):
            path = self.root/endpoint
            key = self.engine.add(f'http://127.0.0.1:{server.server_port}/{endpoint}',path,
                                  speed_limit=1024,expected_hash=SHA)
            deadline = time.monotonic()+5
            while key not in self.engine.task_limiters and time.monotonic()<deadline:
                time.sleep(.02)
            limiter = self.engine.task_limiters[key]
            time.sleep(.15)
            self.assertEqual(self.engine._get(key)['state'],'downloading')
            self.engine.edit_queue([key],speed_limit=512*1024)
            self.assertEqual(limiter.rate,512*1024)
            self.engine.edit_queue([key],speed_limit=0)
            deadline = time.monotonic()+8
            while key in self.engine.workers and time.monotonic()<deadline:
                time.sleep(.02)
            self.assertEqual(self.engine._get(key)['state'],'completed')
            self.assertEqual(path.read_bytes(),DATA)
            self.assertNotIn(key,self.engine.task_limiters)
