"""RC10. Offline matching, non-destructive recovery and process restart."""
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock

from flowdown import relink
from flowdown.engine import DownloadError, Engine, resource_key, source_key
from test_engine import DATA, SHA, Server

WATCH = 'https://www.youtube.com/watch?v=VfDemo12345'
SHORT = 'https://youtu.be/VfDemo12345?si=private-token'
FILE = 'https://files.example.org/doc.bin?sig=private-token&v=2'


class RelinkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder/'library'
        self.engine = Engine(self.db)
        self.addCleanup(lambda: self.engine.close())

    def reopen(self):
        self.engine.close()
        self.engine = Engine(self.db)
        self.engine.vault = Mock()
        return self.engine

    def add(self, url, name, **kw):
        return self.engine.add(url, self.folder/name, start=False, **kw)

    def test_video_aliases_keep_limits_and_hold_schedule(self):
        key = self.add(SHORT, 'video.mp4', video_height=720, speed_limit=12288)
        self.engine._set(key, queue_name='Video')
        when = time.time()+7200
        self.engine.schedule(key, when, repeat_days=7)
        e = self.reopen()
        links = '\n'.join(('https://youtube.com/shorts/VfDemo12345', WATCH, SHORT))
        rows = relink.preview(e, links)
        self.assertEqual([r.status for r in rows], ['ready', 'repeat', 'repeat'])
        self.assertTrue(rows[0].scheduled)
        self.assertNotIn('private-token', repr(rows))
        self.assertFalse(e.has_source(key))
        self.assertEqual(relink.apply(e, links, rows[:1]), (key,))
        self.assertEqual(e.urls[key], WATCH)
        row = e._get(key)
        self.assertEqual(tuple(row[k] for k in ('state','name','queue_name','video_height','speed_limit',
                         'scheduled_at','repeat_days')), ('paused','video.mp4','Video',720,12288,when,7))
        self.assertFalse(e.workers)
        self.assertFalse(e.vault.mock_calls)
        self.assertEqual(self.reopen()._get(key)['state'], 'needs_link')
        with self.engine.lock:
            self.assertNotIn('private-token', '\n'.join(self.engine.db.iterdump()))
        # Windows denies access to manager.lock while the engine owns it.
        # Check persisted bytes only after closing SQLite and its lock file.
        self.engine.close()
        self.assertTrue((self.db/'library.sqlite3').is_file())
        for p in self.db.glob('*'):
            if p.is_file():
                self.assertNotIn(b'private-token', p.read_bytes())

    def test_signed_query_scope_invalid_and_repeated_lines(self):
        a = self.add(FILE, 'first.bin')
        b = self.add(FILE, 'second.bin')
        e = self.reopen()
        links = '\n'.join(['', FILE, FILE, 'ftp://example.org/', 'https://user@host/path',
                          FILE.replace('token','other'), 'https://youtube.com/watch', 'not a URL'])
        rows = relink.preview(e, links)
        self.assertEqual([r.status for r in rows], ['ready','ready','repeat','invalid','invalid',
                                                     'unmatched','invalid','invalid'])
        self.assertTrue(all(r.multiple and r.line == 2 for r in rows[:2]))
        self.assertNotIn('private-token',repr(rows))
        scoped = relink.preview(e,links,[a])
        self.assertFalse(scoped[0].multiple)
        with self.assertRaises(DownloadError):
            relink.apply(e,links,scoped[:1],[b])
        self.assertEqual(relink.apply(e,links,scoped[:1],[a]),(a,))
        self.assertEqual(e.urls,{a:FILE})
        self.assertEqual(e._get(b)['state'],'needs_link')
        self.assertEqual(e.duplicate(FILE)['id'], b)

    def test_reject_stale_review_without_partial_change(self):
        a = self.add(FILE, 'data.bin')
        b = self.add(WATCH, 'clip.mp4')
        e = self.reopen()
        links = FILE+'\n'+WATCH
        rows = relink.preview(e, links)
        e._set(b, speed_limit=10000)
        with self.assertRaises(DownloadError):
            relink.apply(e,links,rows)
        rows = relink.preview(e, links)
        target = self.folder/'clip.mp4'
        target.write_bytes(b'untouched')
        with self.assertRaises(DownloadError):
            relink.apply(e,links,rows)
        self.assertEqual(relink.preview(e,links)[1].status,'exists')
        self.assertEqual(target.read_bytes(), b'untouched')
        self.assertFalse(e.urls)
        self.assertTrue(all(e._get(key)['state']=='needs_link' for key in (a,b)))

    def test_video_replacement_is_checked_on_schedule_and_resume(self):
        a = self.add(WATCH, 'video.mp4')
        b = self.add(FILE, 'file.bin')
        e = self.reopen()
        for key,url in [(a,'https://youtu.be/Other123456'),(a,FILE),(b,SHORT)]:
            with self.assertRaises(DownloadError):
                e.schedule(key,time.time()+3600,new_url=url)
            with self.assertRaises(DownloadError):
                e.resume(key,url)
        self.assertFalse(e.urls)
        e.schedule(a,time.time()+3600,new_url=SHORT)
        self.assertEqual(e.urls[a],SHORT)

    def test_stale_vault_source_cannot_be_reused(self):
        key = self.add(FILE, 'f.bin')
        self.engine.vault = Mock()
        self.engine.remember_source(key)
        e = self.reopen()
        e.vault.read.return_value = FILE+'old'
        with self.assertRaises(DownloadError):
            e.resume_from_vault(key)
        self.assertFalse(e.urls)
        self.assertEqual(e._get(key)['state'],'needs_link')

    def test_legacy_exact_match_and_migration(self):
        key = self.add(FILE,'legacy.bin')
        self.engine._set(key,source_digest=None,resource_key=resource_key(FILE))
        e = self.reopen()
        rows = relink.preview(e,FILE)
        self.assertEqual(rows[0].task,key)
        self.assertEqual(relink.apply(e,FILE,rows),(key,))
        self.assertEqual(e._get(key)['source_digest'],source_key(FILE))

    def test_boundaries_and_missing_folder(self):
        for text in [' \n ', (FILE+'\n')*101, 'z'*(1024*1024+1)]:
            with self.assertRaises(DownloadError):
                relink.preview(self.engine,text)
        self.assertEqual(len(relink.preview(self.engine,(FILE+'\n')*100)),100)
        (self.folder/'temp').mkdir()
        self.add(FILE,'temp/file.bin')
        (self.folder/'temp').rmdir()
        self.assertEqual(relink.preview(self.reopen(),FILE)[0].status,'folder')

    def test_relink_after_process_restart_resumes_segments(self):
        server = Server()
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_port}/slow'
        self.engine.close()
        code = """
from pathlib import Path
from flowdown.engine import Engine
import sys, time
folder = Path(sys.argv[1])
e = Engine(folder/'library')
try:
    key = e.add(sys.argv[2],folder/'data.bin',expected_hash=sys.argv[3],connections=1)
    deadline = time.monotonic()+30
    while time.monotonic()<deadline:
        row = e.list()[0]
        if row['downloaded'] >= 200000 or row['state'] in ('completed','error'):
            break
        time.sleep(.01)
    assert 200000 <= row['downloaded'] < int(sys.argv[4]), row['state']
finally:
    e.close()
"""
        subprocess.run([sys.executable,'-c',code,str(self.folder),url,SHA,str(len(DATA))],
                       check=True, timeout=55, cwd=Path(__file__).resolve().parents[1])
        before = len(server.requested)
        self.assertGreater(before,0)
        e = self.engine = Engine(self.db)
        rows = relink.preview(e,url)
        self.assertEqual(len(rows),1)
        key, = relink.apply(e,url,rows)
        self.assertEqual(len(server.requested),before)
        self.assertEqual(e._get(key)['state'],'paused')
        e.resume(key)
        deadline = time.monotonic()+45
        while time.monotonic()<deadline:
            row = e._get(key)
            if row['state'] in ('completed','error','needs_link'):
                break
            time.sleep(.03)
        self.assertEqual(row['state'],'completed',row['error'])
        self.assertTrue(any(start>0 and ranged for _,start,_,ranged in server.requested[before:]))
        self.assertEqual((self.folder/'data.bin').read_bytes(),DATA)
