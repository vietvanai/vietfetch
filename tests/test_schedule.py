"""Scheduling tests using an isolated HTTP fixture and real transfers."""
import sqlite3, tempfile, threading, time, unittest
from contextlib import closing
from pathlib import Path
from flowdown.engine import Engine, DownloadError
from flowdown.schedule import parse_time, format_time, validate_window
from test_engine import Server, DATA, SHA

class TestScheduleTime(unittest.TestCase):
    def test_offsets_roundtrip(self):
        a=parse_time('2026-12-02 01:00+07:00')
        self.assertEqual(a,parse_time('2026-12-01T18:00:00Z'))
        self.assertEqual(a,parse_time(format_time(a)))
        self.assertNotEqual(parse_time('2026-11-01 01:30-04:00'),parse_time('2026-11-01 01:30-05:00'))
    def test_invalid_and_past(self):
        for s in ('2026-12-02 01:00','2026-02-30T01:00+07:00','2026-12-02 25:00+07:00','tomorrow','2026-12-02 01:00+25:00','2026-12-02 01:00+00:99'):
            with self.subTest(s=s):
                with self.assertRaises(ValueError):parse_time(s)
        for start,end in ((90,None),(110,110),(110,109),(float('nan'),None),(110,float('inf'))):
            with self.subTest(start=start,end=end):
                with self.assertRaises(ValueError):validate_window(start,end,100)

class TestScheduler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=Server(); cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls): cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name);self.db=self.folder/'library';self.engine=Engine(self.db);self.server.requested.clear()
    def tearDown(self):self.engine.close();self.temp.cleanup()
    def add(self,path='/file',name='test.bin',**kwargs):return self.engine.add(self.base+path,self.folder/name,start=False,expected_hash=SHA,**kwargs)
    def row(self,id):return next(r for r in self.engine.list() if r['id']==id)
    def wait(self,id,states,timeout=12):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            r=self.row(id)
            with self.engine.lock: busy=id in self.engine.workers
            if r['state'] in states and not busy:return r
            time.sleep(.02)
        self.fail(f'Condition timed out: {self.row(id)["state"]}')
    def test_starts_only_when_due(self):
        id=self.add();self.engine.schedule(id,time.time()+.75)
        time.sleep(.25);self.assertEqual(self.row(id)['state'],'scheduled');self.assertEqual(self.server.requested,[])
        r=self.wait(id,('completed','error'));self.assertEqual(r['state'],'completed',r['error']);self.assertEqual((self.folder/'test.bin').read_bytes(),DATA);self.assertIsNone(r['scheduled_at'])
    def test_cancel_prevents_requests(self):
        id=self.add();self.engine.schedule(id,time.time()+.5);self.engine.pause(id);time.sleep(.8)
        self.assertEqual(self.row(id)['state'],'paused');self.assertIsNone(self.row(id)['scheduled_at']);self.assertEqual(self.server.requested,[])
    def test_stop_preserves_checkpoint(self):
        id=self.add('/slow',connections=1,speed_limit=2*1024*1024);now=time.time();self.engine.schedule(id,now+.25,now+1.2)
        r=self.wait(id,('paused','error'));self.assertEqual(r['state'],'paused',r['error']);self.assertGreater(r['downloaded'],0);self.assertFalse((self.folder/'test.bin').exists());self.assertTrue(list(self.folder.glob('.flowdown-*/*.json')))
        self.engine.resume(id);r=self.wait(id,('completed','error'));self.assertEqual(r['state'],'completed',r['error']);self.assertEqual((self.folder/'test.bin').read_bytes(),DATA)
    def test_expired_window_cannot_start_after_queue_releases(self):
        first=self.engine.add(self.base+'/slow',self.folder/'block.bin',connections=1,speed_limit=1024*1024)
        id=self.add('/file');now=time.time();self.engine.schedule(id,now+.2,now+.8)
        r=self.wait(id,('paused','error'));self.assertEqual(r['state'],'paused',r['error']);self.assertIn('window ended',r['error'])
        self.engine.pause(first);self.wait(first,('paused','completed'));time.sleep(.3);self.assertFalse(any(x[0]=='/file' for x in self.server.requested))
    def test_restart_requires_explicit_url_and_new_schedule(self):
        id=self.add('/file?token=SECRET_SCHEDULE_TOKEN');start=time.time()+.7;self.engine.schedule(id,start)
        self.engine.close();self.engine=Engine(self.db);self.assertEqual(self.row(id)['state'],'needs_link');self.assertEqual(self.row(id)['scheduled_at'],start)
        time.sleep(.9);self.assertEqual(self.server.requested,[])
        for f in self.db.glob('library.sqlite3*'):self.assertNotIn(b'SECRET_SCHEDULE_TOKEN',f.read_bytes())
        with self.assertRaises(DownloadError):self.engine.schedule(id,time.time()+1)
        self.engine.schedule(id,time.time()+.4,new_url=self.base+'/file?token=renewed');r=self.wait(id,('completed','error'));self.assertEqual(r['state'],'completed',r['error'])
    def test_resume_now_cancels_schedule(self):
        id=self.add();self.engine.schedule(id,time.time()+30);self.engine.resume(id);r=self.wait(id,('completed','error'));self.assertEqual(r['state'],'completed',r['error']);self.assertIsNone(r['scheduled_at'])
    def test_schedule_rejects_active_and_completed(self):
        id=self.engine.add(self.base+'/slow',self.folder/'test.bin',speed_limit=2*1024*1024)
        with self.assertRaises(DownloadError):self.engine.schedule(id,time.time()+10)
        self.assertEqual(self.wait(id,('completed','error'))['state'],'completed')
        with self.assertRaises(DownloadError):self.engine.schedule(id,time.time()+10)
    def test_v02_db_migration_preserves_record(self):
        id=self.add();self.engine.close()
        with closing(sqlite3.connect(self.db/'library.sqlite3')) as conn, conn:
            conn.execute('ALTER TABLE downloads DROP COLUMN scheduled_at');conn.execute('ALTER TABLE downloads DROP COLUMN stop_at')
        self.engine=Engine(self.db);r=self.row(id);self.assertEqual(r['id'],id);self.assertEqual(r['expected_hash'],SHA);self.assertIsNone(r['scheduled_at']);self.assertEqual(r['state'],'needs_link')

    def test_cancel_saved_schedule_after_restart(self):
        id=self.add();self.engine.schedule(id,time.time()+60);self.engine.close();self.engine=Engine(self.db)
        self.engine.cancel_schedule(id);r=self.row(id);self.assertIsNone(r['scheduled_at']);self.assertEqual(r['state'],'needs_link');self.assertEqual(self.server.requested,[])
