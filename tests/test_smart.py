"""Integration tests for the shared limiter, bounded retry and priority queue."""
import hashlib
import http.server
import re
import sqlite3
from contextlib import closing
import tempfile
import threading
import time
import unittest
from email.utils import formatdate
from pathlib import Path
from flowdown.engine import Engine, DownloadError, retry_after_seconds
from test_engine import DATA, SHA, Handler, Server

class FaultHandler(Handler):
    def do_GET(self):
        s=self.server; path=self.path.split('?')[0]
        rg=self.headers.get('Range')
        with s.mutex:
            s.events.append((path,rg,time.monotonic()))
            attempt=sum(x[0]==path for x in s.events)
        if path in ('/recover','/always','/long','/window','/pause-retry','/restart-retry','/disabled','/same-host','/budget','/disable-pending') and (attempt==1 or path in ('/always','/long','/budget')):
            self.send_response(429 if path in ('/recover','/same-host','/long') else 503)
            self.send_header('Retry-After','600' if path=='/long' else '2' if path in ('/recover','/same-host','/window','/pause-retry','/restart-retry','/disable-pending') else '0')
            self.end_headers(); return
        if path=='/interrupt' and rg and rg!='bytes=0-0':
            with s.mutex:
                first=not s.interrupted
                if first:s.interrupted=True
            if first:
                a,b=map(int,re.fullmatch(r'bytes=(\d+)-(\d+)',rg).groups())
                self.send_response(206);self.send_header('ETag',s.etag);self.send_header('Content-Range',f'bytes {a}-{b}/{len(DATA)}');self.send_header('Content-Length',str(b-a+1));self.end_headers()
                self.wfile.write(DATA[a:a+min(600000,b-a+1)]);self.wfile.flush();self.close_connection=True;return
        return super().do_GET()

class FaultServer(Server):
    def __init__(self):
        super().__init__(); self.RequestHandlerClass=FaultHandler; self.events=[]; self.interrupted=False

class SmartTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name);self.db=self.folder/'library';self.engine=Engine(self.db)
        self.server=FaultServer();self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.url=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.engine.close();self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def add(self,path,name='test.bin',**kw):return self.engine.add(self.url+path,self.folder/name,expected_hash=SHA,**kw)
    def row(self,id):return next(r for r in self.engine.list() if r['id']==id)
    def wait(self,id,states,timeout=15):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            r=self.row(id)
            with self.engine.lock:busy=id in self.engine.workers
            if r['state'] in states and not busy:return r
            time.sleep(.02)
        self.fail(f'Timeout: {self.row(id)}')
    def completed(self,id):
        r=self.wait(id,('completed','error','needs_link'));self.assertEqual(r['state'],'completed',r['error']);self.assertEqual(Path(r['target']).read_bytes(),DATA);return r
    def test_retry_after_parser(self):
        self.assertEqual(retry_after_seconds('15'),15);self.assertEqual(retry_after_seconds(formatdate(1000,usegmt=True),now=990),10)
        for x in ('garbage','-1','',None):self.assertEqual(retry_after_seconds(x),0)
        self.assertEqual(retry_after_seconds(formatdate(1000,usegmt=True),now=1100),0)
    def test_retry_after_respected_and_completes(self):
        id=self.add('/recover');r=self.completed(id);self.assertEqual(r['retry_count'],1)
        events=[e for e in self.server.events if e[0]=='/recover'];self.assertGreaterEqual(events[1][2]-events[0][2],1.95)
    def test_partial_retry_uses_checkpoint(self):
        id=self.add('/interrupt',connections=2);r=self.completed(id);self.assertEqual(r['retry_count'],1)
        # One partially written segment must continue at a non-original offset.
        originals={0,len(DATA)//2};starts=[int(e[1].split('=')[1].split('-')[0]) for e in self.server.events if e[1] and e[1]!='bytes=0-0']
        self.assertTrue(any(a not in originals for a in starts),starts)
    def test_budget_exhausted(self):
        self.engine.configure(0,1);id=self.add('/budget');r=self.wait(id,('error',));self.assertEqual(r['retry_count'],1);self.assertEqual(len(self.server.events),2);self.assertFalse((self.folder/'test.bin').exists())
    def test_permanent_error_no_retry(self):
        id=self.add('/expired');r=self.wait(id,('needs_link',));self.assertEqual(r['retry_count'],0);self.assertEqual(len(self.server.events),1)
    def test_long_retry_after_no_auto_retry(self):
        id=self.add('/long');r=self.wait(id,('error',));self.assertEqual(r['retry_count'],0)
        self.engine.resume(id);time.sleep(.4);self.assertEqual(self.row(id)['state'],'queued');self.assertEqual(len(self.server.events),1)
    def test_pause_retry(self):
        id=self.add('/pause-retry');self.wait(id,('retry_wait',));self.engine.pause(id);time.sleep(2.25);self.assertEqual(self.row(id)['state'],'paused');self.assertEqual(len(self.server.events),1)
    def test_retry_window_no_late_transfer(self):
        id=self.add('/window',start=False);now=time.time();self.engine.schedule(id,now+.25,now+1.4);self.wait(id,('paused',));time.sleep(2.1);self.assertEqual(len(self.server.events),1)
    def test_restart_retry_needs_link(self):
        id=self.add('/restart-retry?token=private');self.wait(id,('retry_wait',));self.engine.close();self.engine=Engine(self.db);time.sleep(2.15);self.assertEqual(self.row(id)['state'],'needs_link');self.assertEqual(len(self.server.events),1)
        self.assertIsNone(self.row(id)['retry_at']);self.assertEqual(self.row(id)['retry_count'],0)
        for p in self.db.glob('library.sqlite3*'):self.assertNotIn(b'token=private',p.read_bytes())
    def test_disable_retry(self):
        self.engine.configure(0,0);id=self.add('/disabled');r=self.wait(id,('error',));self.assertEqual(r['retry_count'],0);self.assertEqual(len(self.server.events),1)
    def test_disable_pending_retry(self):
        id=self.add('/disable-pending');self.wait(id,('retry_wait',));self.engine.configure(0,0);time.sleep(2.2);self.assertEqual(self.row(id)['state'],'error');self.assertEqual(len(self.server.events),1)
    def test_same_host_cooldown(self):
        id=self.add('/same-host');self.wait(id,('retry_wait',));other=self.add('/file','other.bin');time.sleep(.4);self.assertEqual(self.row(other)['state'],'queued');self.assertEqual(len(self.server.events),1);self.completed(id);self.completed(other)
    def test_global_limit_across_two_hosts(self):
        rate=2*1024*1024;self.engine.configure(rate,0);t=time.monotonic();a=self.add('/file','a.bin',connections=2)
        b=self.engine.add(self.url.replace('127.0.0.1','localhost')+'/file',self.folder/'b.bin',connections=2,expected_hash=SHA)
        self.completed(a);self.completed(b);elapsed=time.monotonic()-t;self.assertGreaterEqual(elapsed,(2*len(DATA)-131072)/rate*.96)
        # Distinct hostnames really reached the fixture before the first transfer finished.
        self.assertGreaterEqual(self.server.peak,2)
    def test_change_global_limit_releases_waiters(self):
        self.engine.configure(1024,0);id=self.add('/file',connections=1)
        end=time.monotonic()+3
        while time.monotonic()<end and self.row(id)['state']!='downloading':time.sleep(.02)
        self.assertEqual(self.row(id)['state'],'downloading');t=time.monotonic();self.engine.configure(0,0);self.completed(id);self.assertLess(time.monotonic()-t,4)
    def test_pause_while_global_limited(self):
        self.engine.configure(1024,0);id=self.add('/file',connections=1);end=time.monotonic()+3
        while time.monotonic()<end and self.row(id)['state']!='downloading':time.sleep(.02)
        t=time.monotonic();self.engine.pause(id);self.wait(id,('paused',));self.assertLess(time.monotonic()-t,2)
    def test_priority_without_preemption(self):
        block=self.add('/slow','first.bin',connections=1,speed_limit=2*1024*1024);low=self.add('/low','low.bin');high=self.add('/high','high.bin');self.engine.set_queue(low,'Work',-1);self.engine.set_queue(high,'Work',1)
        self.assertIn(self.row(block)['state'],('probing','downloading'));self.completed(block);self.completed(high);self.completed(low)
        paths=[e[0] for e in self.server.events];self.assertLess(paths.index('/high'),paths.index('/low'))
    def test_settings_and_queue_survive_restart(self):
        id=self.add('/file',start=False);self.engine.configure(2**20,3);self.engine.set_queue(id,'Work',1);self.engine.close();self.engine=Engine(self.db)
        self.assertEqual(self.engine.settings(),{'global_limit':2**20,'max_retries':3});r=self.row(id);self.assertEqual((r['queue_name'],r['priority'],r['state']),('Work',1,'needs_link'))
    def test_invalid_settings_no_partial_update(self):
        id=self.add('/file',start=False);before=self.engine.settings()
        for args in ((-1,1),(1024,6),(True,2)):
            with self.assertRaises(DownloadError):self.engine.configure(*args)
        self.assertEqual(self.engine.settings(),before)
        with self.assertRaises(DownloadError):self.engine.set_queue(id,'x'*41,1)
        with self.assertRaises(DownloadError):self.engine.set_queue(id,'Work',8)
        self.assertEqual(self.row(id)['queue_name'],'')
    def test_v04_migration(self):
        id=self.add('/file',start=False);self.engine.close()
        with closing(sqlite3.connect(self.db/'library.sqlite3')) as c, c:
            for col in ('retry_at','retry_count','priority','queue_name'):c.execute('ALTER TABLE downloads DROP COLUMN '+col)
            c.execute('DROP TABLE settings')
        self.engine=Engine(self.db);r=self.row(id);self.assertEqual(r['id'],id);self.assertEqual((r['queue_name'],r['priority'],r['retry_count']),('',0,0));self.assertEqual(r['expected_hash'],SHA)
