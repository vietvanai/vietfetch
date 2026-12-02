"""Group controls must preserve checkpoints, schedules and explicit consent."""
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from pathlib import Path
from flowdown.engine import Engine, DownloadError
from flowdown.categories import category_for
from test_engine import Server, DATA, SHA

class Groups(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.dir=Path(self.temp.name)
        self.engine=Engine(self.dir/'library',max_active=1)
        self.server=Server(); self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.base=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.engine.close(); self.server.shutdown(); self.server.server_close(); self.thread.join(); self.temp.cleanup()
    def add(self,name,group='Work',path='/slow',priority=0):
        i=self.engine.add(self.base+path,self.dir/name,start=False,expected_hash=SHA); self.engine.set_queue(i,group,priority); return i
    def row(self,i): return next(r for r in self.engine.list() if r['id']==i)
    def wait(self,fn,timeout=12):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if fn():return
            time.sleep(.02)
        self.fail('Timed out')
    def test_exact_group_pause_resume_integrity(self):
        a = self.add('a.zip', priority=1)
        b = self.add('b.pdf')
        other = self.add('other.png', 'Personal')
        progress_ready = threading.Event()
        pause_checked = threading.Event()
        update_progress = self.engine._update_progress

        def hold_after_progress(download_id, downloaded, *args):
            update_progress(download_id, downloaded, *args)
            if download_id == a and 0 < downloaded < len(DATA):
                progress_ready.set()
                pause_checked.wait(timeout=20)

        with patch.object(self.engine, '_update_progress', side_effect=hold_after_progress):
            try:
                self.assertEqual(self.engine.group_action('Work', 'resume')['changed'], 2)
                self.assertTrue(progress_ready.wait(timeout=12), self.row(a))
                self.assertEqual(self.row(a)['state'], 'downloading')
                self.assertEqual(self.row(b)['state'], 'queued')
                self.assertEqual(self.engine.group_action('Work', 'pause')['changed'], 2)
            finally:
                pause_checked.set()
        self.wait(lambda:all(self.row(i)['state']=='paused' and i not in self.engine.workers for i in (a,b)))
        self.assertGreater(self.row(a)['downloaded'],0);self.assertEqual(self.row(other)['state'],'paused')
        self.server.requested.clear(); self.assertEqual(self.engine.group_action('Work','resume')['changed'],2)
        self.wait(lambda:all(self.row(i)['state']=='completed' for i in (a,b)))
        for n in ('a.zip','b.pdf'):self.assertEqual((self.dir/n).read_bytes(),DATA)
        self.assertEqual(self.row(a)['actual_hash'],SHA)
        self.assertFalse((self.dir/'other.png').exists())
        self.assertEqual(self.engine.group_action('Work','pause')['skipped'],2)
    def test_priority_before_dispatch(self):
        a=self.add('low.bin',path='/slow',priority=-1); b=self.add('high.bin',path='/file',priority=1)
        self.engine.group_action('Work','resume'); self.wait(lambda:bool(self.server.requested))
        self.assertEqual(self.server.requested[0][0],'/file')
        self.wait(lambda:self.row(a)['state']=='completed' and self.row(b)['state']=='completed')
    def test_pause_cancels_one_time_window(self):
        a=self.add('a.zip'); self.engine.schedule(a,time.time()+1,time.time()+4)
        self.assertEqual(self.engine.group_action('Work','pause')['schedules_cancelled'],1)
        self.assertIsNone(self.row(a)['scheduled_at']);time.sleep(1.2);self.assertEqual(self.server.requested,[])
    def test_resume_skips_schedule_and_single_restart(self):
        a=self.add('a.zip');b=self.add('b.zip');c=self.add('c.zip');d=self.add('d.zip')
        self.engine.schedule(a,time.time()+20);self.engine._set(b,mode='single',downloaded=100)
        self.engine._set(c,state='error');self.engine.urls.pop(d)
        r=self.engine.group_action('Work','resume');self.assertEqual((r['changed'],r['skipped'],r['needs_link'],r['needs_review']),(0,1,1,2)); self.assertEqual(self.server.requested,[])
    def test_restart_no_implicit_network(self):
        a=self.add('a.zip');self.engine.close();self.engine=Engine(self.dir/'library')
        self.assertEqual(self.engine.group_action('Work','resume')['needs_link'],1);self.assertEqual(self.server.requested,[]); self.assertEqual(self.row(a)['state'],'needs_link')
    def test_invalid_group_and_action(self):
        self.add('a.zip');self.assertEqual(self.engine.group_action('work','resume')['total'],0)
        with self.assertRaises(DownloadError):self.engine.group_action(None,'resume')
        with self.assertRaises(DownloadError):self.engine.group_action('Work','delete')
    def test_category_read_only(self):
        expected={'A.PDF':'documents','image.JpEg':'images','clip.MP4':'video','music.flac':'audio','a.tar.gz':'archives','setup.MSI':'applications','unknown':'other','a.pdf.exe':'applications'}
        for name,category in expected.items():self.assertEqual(category_for(name),category)
        self.assertEqual(list(self.dir.glob('*.PDF')),[])
