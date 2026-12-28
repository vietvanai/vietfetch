import hashlib
import http.server
import re
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from flowdown.engine import Engine, DownloadError, validate_url, suggested_name, split_ranges

DATA = bytes(range(251)) * 16000
SHA = hashlib.sha256(DATA).hexdigest()

class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # Numeric loopback only. Avoid reverse DNS during fixture startup on macOS.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address

    def __init__(self):
        super().__init__(('127.0.0.1',0),Handler)
        self.etag='"fixture-v1"'; self.requested=[]; self.active=0; self.peak=0; self.mutex=threading.Lock()

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        s=self.server; path=self.path.split('?')[0]; data=b'' if path=='/empty' else DATA
        if path=='/expired': self.send_error(403); return
        if path=='/throttled': self.send_response(429); self.send_header('Retry-After','5'); self.end_headers(); return
        match=re.fullmatch(r'bytes=(\d+)-(\d+)',self.headers.get('Range',''))
        a,b=0,len(data)-1; ranged=bool(match and path not in ('/single','/unknown','/truncated'))
        if ranged:
            a,b=map(int,match.groups())
            if a>=len(data): self.send_error(416); return
            if self.headers.get('If-Range') and self.headers['If-Range'] != s.etag: ranged=False; a,b=0,len(data)-1
        with s.mutex:
            s.requested.append((path,a,b,ranged)); s.active+=1; s.peak=max(s.active,s.peak)
        try:
            self.send_response(206 if ranged else 200)
            if path!='/weak': self.send_header('ETag',s.etag)
            else: self.send_header('ETag','W/"weak"')
            if ranged: self.send_header('Content-Range',f'bytes {a if path!="/bad_range" or a==b==0 else a+1}-{b}/{len(data)}')
            if path!='/unknown' and not (path=='/oversized' and ranged and a!=b): self.send_header('Content-Length',str(b-a+1))
            self.end_headers()
            payload=data[a:b+1]
            if path=='/truncated': payload=payload[:len(payload)//2]
            if path=='/bad_data' and a!=b: payload=bytes([payload[0]^1])+payload[1:]
            if path=='/oversized' and ranged and a!=b: payload+=b'x'
            for offset in range(0,len(payload),32768):
                self.wfile.write(payload[offset:offset+32768]); self.wfile.flush()
                if path in ('/slow','/rotate','/collision'): time.sleep(.014)
        except (BrokenPipeError, ConnectionResetError): pass
        finally:
            with s.mutex: s.active-=1

class TestEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=Server(); cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close(); cls.thread.join()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.db=self.root/'library'; self.engine=Engine(self.db)
        self.server.etag='"fixture-v1"'; self.server.requested.clear(); self.server.peak=0
    def tearDown(self): self.engine.close(); self.tmp.cleanup()
    def add(self,path='/file',name='test.bin',**kw): return self.engine.add(self.base+path,self.root/name,**kw)
    def status(self,id): return next(r for r in self.engine.list() if r['id']==id)
    def wait(self,id,states=('completed','error','needs_link','paused'),timeout=15):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            r=self.status(id)
            with self.engine.lock: busy=id in self.engine.workers
            if r['state'] in states and not busy: return r
            time.sleep(.02)
        self.fail(f'timed out: {self.status(id)["state"]}')
    def wait_progress(self,id):
        end=time.monotonic()+5
        while time.monotonic()<end:
            r=self.status(id)
            if 0<r['downloaded']<len(DATA) and r['state']=='downloading': return
            time.sleep(.01)
        self.fail('no partial progress')
    def test_parallel_exact_hash(self):
        id=self.add(expected_hash=SHA,connections=4); r=self.wait(id)
        self.assertEqual(r['state'],'completed',r['error']); self.assertEqual(r['actual_hash'],SHA)
        self.assertEqual((self.root/'test.bin').read_bytes(),DATA)
        self.assertGreaterEqual(sum(x[3] and x[1]!=x[2] for x in self.server.requested),4)
    def test_pause_resume(self):
        id=self.add('/slow',expected_hash=SHA); self.wait_progress(id); self.engine.pause(id)
        r=self.wait(id); self.assertEqual(r['state'],'paused'); self.assertGreater(r['downloaded'],0)
        self.server.requested.clear(); self.engine.resume(id); r=self.wait(id)
        self.assertEqual(r['state'],'completed',r['error']); self.assertEqual((self.root/'test.bin').read_bytes(),DATA)
        original={a for a,b in split_ranges(len(DATA),4)}
        self.assertTrue(any(x[3] and x[1]!=x[2] and x[1] not in original for x in self.server.requested))
    def test_restart_recovery(self):
        id=self.add('/slow'); self.wait_progress(id); self.engine.pause(id); self.wait(id)
        self.engine.close(); self.engine=Engine(self.db)
        self.assertEqual(self.status(id)['state'],'needs_link'); self.engine.resume(id,self.base+'/slow')
        r=self.wait(id); self.assertEqual(r['state'],'completed',r['error']); self.assertEqual((self.root/'test.bin').read_bytes(),DATA)
    def test_hard_process_kill_recovery(self):
        self.engine.close()
        script="import sys,time; from pathlib import Path; from flowdown.engine import Engine; e=Engine(Path(sys.argv[1])); e.add(sys.argv[2],Path(sys.argv[3]),connections=1,speed_limit=1048576); time.sleep(40)"
        child=subprocess.Popen([sys.executable,'-c',script,str(self.db),self.base+'/slow',str(self.root/'test.bin')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+12
            while time.monotonic()<deadline and not list(self.root.glob('.flowdown-*/*.json')):
                if child.poll() is not None: self.fail('worker exited before crash fixture')
                time.sleep(.02)
            self.assertTrue(list(self.root.glob('.flowdown-*/*.json')),'no committed checkpoint')
        finally:
            child.kill(); child.wait(); self.engine=Engine(self.db)
        row=self.engine.list()[0]; self.assertEqual(row['state'],'needs_link')
        self.server.requested.clear(); self.engine.resume(row['id'],self.base+'/slow')
        r=self.wait(row['id']); self.assertEqual(r['state'],'completed',r['error']); self.assertEqual((self.root/'test.bin').read_bytes(),DATA)
        self.assertTrue(any(x[3] and x[1]>0 for x in self.server.requested))
    def test_oversized_segment_never_published_on_retry(self):
        id=self.add('/oversized',connections=1); r=self.wait(id); self.assertEqual(r['state'],'error')
        self.engine.resume(id); r=self.wait(id); self.assertEqual(r['state'],'error'); self.assertFalse((self.root/'test.bin').exists())
    def test_real_parallel_workers(self):
        id=self.add('/slow',connections=4); r=self.wait(id); self.assertEqual(r['state'],'completed',r['error']); self.assertGreaterEqual(self.server.peak,2)
    def test_changed_etag_blocks(self):
        id=self.add('/rotate'); self.wait_progress(id); self.engine.pause(id); self.wait(id)
        self.server.etag='"v2"'; self.engine.resume(id)
        r=self.wait(id); self.assertEqual(r['state'],'error'); self.assertIn('identity changed',r['error']); self.assertFalse((self.root/'test.bin').exists())
        self.assertTrue(list(self.root.glob('.flowdown-*/*.part')))
    def test_changed_url_requires_hash(self):
        id=self.add('/slow?token=private'); self.wait_progress(id); self.engine.pause(id); self.wait(id)
        self.engine.resume(id,self.base+'/slow?token=renewed'); r=self.wait(id)
        self.assertEqual(r['state'],'error'); self.assertFalse((self.root/'test.bin').exists())
        for f in self.db.glob('library.sqlite3*'): self.assertNotIn(b'token=private',f.read_bytes())
    def test_refresh_with_trusted_hash(self):
        id=self.add('/slow?token=private',expected_hash=SHA); self.wait_progress(id); self.engine.pause(id); self.wait(id)
        self.engine.resume(id,self.base+'/slow?token=renewed'); r=self.wait(id)
        self.assertEqual(r['state'],'completed',r['error']); self.assertEqual((self.root/'test.bin').read_bytes(),DATA)
    def test_corrupt_checkpoint_blocks(self):
        id=self.add('/slow'); self.wait_progress(id); self.engine.pause(id); self.wait(id)
        part=next(p for p in self.root.glob('.flowdown-*/*.part') if p.stat().st_size)
        with part.open('r+b') as f: f.write(b'\xff')
        self.engine.resume(id); r=self.wait(id); self.assertEqual(r['state'],'error'); self.assertIn('checkpoint',r['error'])
    def test_no_range(self):
        id=self.add('/single'); r=self.wait(id); self.assertEqual(r['state'],'completed',r['error']); self.assertEqual(r['mode'],'single'); self.assertEqual((self.root/'test.bin').read_bytes(),DATA)
    def test_weak_etag_falls_back(self):
        id=self.add('/weak'); r=self.wait(id); self.assertEqual(r['state'],'completed',r['error']); self.assertEqual(r['mode'],'single')
    def test_unknown_size(self):
        id=self.add('/unknown',expected_hash=SHA); r=self.wait(id); self.assertEqual(r['state'],'completed',r['error']); self.assertEqual(r['downloaded'],len(DATA))
    def test_empty_file(self):
        id=self.add('/empty'); r=self.wait(id); self.assertEqual(r['state'],'completed',r['error']); self.assertEqual((self.root/'test.bin').stat().st_size,0)
    def test_wrong_range(self):
        id=self.add('/bad_range'); r=self.wait(id); self.assertEqual(r['state'],'error'); self.assertFalse((self.root/'test.bin').exists())
    def test_truncated(self):
        id=self.add('/truncated'); r=self.wait(id); self.assertEqual(r['state'],'error'); self.assertFalse((self.root/'test.bin').exists())
    def test_bad_hash(self):
        id=self.add('/bad_data',expected_hash=SHA); r=self.wait(id); self.assertEqual(r['state'],'error'); self.assertIn('SHA-256 mismatch',r['error']); self.assertFalse((self.root/'test.bin').exists())
    def test_existing_file_protected(self):
        p=self.root/'test.bin'; p.write_bytes(b'keep'); self.assertRaises(DownloadError,self.add); self.assertEqual(p.read_bytes(),b'keep')
    def test_late_collision_protected(self):
        id=self.add('/collision'); self.wait_progress(id); p=self.root/'test.bin'; p.write_bytes(b'keep'); r=self.wait(id)
        self.assertEqual(r['state'],'error'); self.assertEqual(p.read_bytes(),b'keep')
    def test_expired_and_throttle(self):
        id=self.add('/expired'); self.assertEqual(self.wait(id)['state'],'needs_link')
        id=self.add('/throttled',name='b.bin'); r=self.wait(id); self.assertEqual(r['state'],'error'); self.assertIn('429',r['error'])
    def test_queue_and_remove_keeps_file(self):
        a=self.add('/slow',name='a.bin'); b=self.add('/file',name='b.bin'); self.assertEqual(self.status(b)['state'],'queued')
        self.assertEqual(self.wait(a)['state'],'completed'); self.assertEqual(self.wait(b)['state'],'completed'); self.engine.remove(a); self.assertTrue((self.root/'a.bin').exists())
    def test_limit(self):
        start=time.monotonic(); id=self.add(speed_limit=2*1024*1024); r=self.wait(id); self.assertEqual(r['state'],'completed',r['error']); self.assertGreaterEqual(time.monotonic()-start,len(DATA)/(2*1024*1024)*.9)
    def test_input_and_single_instance(self):
        for u in ('file:///tmp/a','https://user:pass@example.com/file','https://','https://x/a b'):
            self.assertRaises(DownloadError,validate_url,u)
        self.assertEqual(suggested_name('https://x/CON.txt'),'_CON.txt')
        self.assertRaises(DownloadError,Engine,self.db)

if __name__=='__main__': unittest.main()
