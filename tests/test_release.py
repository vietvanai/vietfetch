"""Release-critical fault injection and real local HTTP publication tests."""
import errno
import hashlib
import http.server
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from collections import namedtuple
from pathlib import Path
from unittest.mock import patch

from flowdown import engine as eng
from flowdown.engine import Engine
from test_engine import Server, DATA, SHA

Space = namedtuple('Space', 'total used free')

class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=Server()
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.db=self.root/'library'; self.engine=Engine(self.db)
        self.server.etag='"fixture-v1"'; self.server.requested.clear()
    def tearDown(self):
        if self.engine is not None: self.engine.close()
        self.tmp.cleanup()
    def add(self,path='/file',**kw):
        return self.engine.add(self.base+path,self.root/'download.bin',**kw)
    def wait(self,id,timeout=30):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            row=self.engine._get(id)
            with self.engine.lock: busy=id in self.engine.workers
            if row['state'] in ('completed','paused','error','needs_link') and not busy: return row
            time.sleep(.02)
        self.fail('Timed out')
    def reopen(self):
        if self.engine is not None:self.engine.close()
        self.engine=Engine(self.db)
    def crash_during_publish(self,after):
        self.engine.close(); self.engine=None
        code='''import os,sys,time
from pathlib import Path
from flowdown.engine import Engine
real=os.link
def crash(src,dst,*a,**k):
    if sys.argv[4]=='after': real(src,dst,*a,**k)
    os._exit(93)
os.link=crash
e=Engine(Path(sys.argv[1])); e.add(sys.argv[2],Path(sys.argv[3]),expected_hash=sys.argv[5]); time.sleep(30)
'''
        child=subprocess.run([sys.executable,'-c',code,str(self.db),self.base+'/file',str(self.root/'download.bin'),'after' if after else 'before',SHA],capture_output=True,timeout=35)
        self.assertEqual(child.returncode,93,child.stderr.decode(errors='replace'))
        self.assertEqual((self.root/'download.bin').exists(),after)
        self.assertTrue(list(self.root.glob('.flowdown-*/final.tmp')))
    def test_process_crash_after_publish_recovers_without_network(self):
        self.crash_during_publish(True); self.server.requested.clear(); self.reopen()
        row=self.engine.list()[0]
        self.assertEqual(row['state'],'completed',row['error']); self.assertEqual(row['actual_hash'],SHA)
        self.assertIsNone(row['publish_hash']); self.assertEqual((self.root/'download.bin').read_bytes(),DATA)
        self.assertEqual(self.server.requested,[]); self.assertFalse(list(self.root.glob('.flowdown-*')))
    def test_process_crash_before_publish_requires_link_and_preserves_parts(self):
        self.crash_during_publish(False); self.reopen(); row=self.engine.list()[0]
        self.assertEqual(row['state'],'needs_link'); self.assertTrue(list(self.root.glob('.flowdown-*/*.part')))
        self.assertFalse((self.root/'download.bin').exists())
        self.engine.resume(row['id'],self.base+'/file'); row=self.wait(row['id'])
        self.assertEqual(row['state'],'completed',row['error']); self.assertEqual((self.root/'download.bin').read_bytes(),DATA)
    def test_recovery_refuses_different_inode_even_if_bytes_match(self):
        self.crash_during_publish(True); target=self.root/'download.bin'; target.unlink(); target.write_bytes(DATA)
        self.reopen(); row=self.engine.list()[0]
        self.assertEqual(row['state'],'needs_link'); self.assertTrue(list(self.root.glob('.flowdown-*/final.tmp')))
        self.assertEqual(target.read_bytes(),DATA)
    def test_recovery_refuses_modified_published_inode(self):
        self.crash_during_publish(True); target=self.root/'download.bin'
        with target.open('r+b') as f:f.write(b'changed!')
        self.reopen(); row=self.engine.list()[0]
        self.assertEqual(row['state'],'needs_link'); self.assertTrue(target.read_bytes().startswith(b'changed!'))
        self.assertTrue(list(self.root.glob('.flowdown-*/final.tmp')))
    def test_low_space_preflight_never_publishes(self):
        with patch('flowdown.engine.shutil.disk_usage',return_value=Space(100,90,10)):
            id=self.add(); row=self.wait(id)
        self.assertEqual(row['state'],'error'); self.assertIn('Insufficient disk space',row['error']); self.assertFalse((self.root/'download.bin').exists())
        self.engine.resume(id); self.assertEqual(self.wait(id)['state'],'completed')
    def test_unknown_size_merge_space_check(self):
        with patch('flowdown.engine.shutil.disk_usage',return_value=Space(100,90,10)):
            id=self.add('/unknown',expected_hash=SHA); row=self.wait(id)
        self.assertEqual(row['state'],'error'); self.assertIn('Insufficient disk space',row['error'])
        self.assertFalse((self.root/'download.bin').exists()); self.assertEqual(next(self.root.glob('.flowdown-*/single.part')).read_bytes(),DATA)
    def test_checkpoint_disk_full_preserves_committed_prefix(self):
        real=eng.checkpoint; calls=0
        def injected(*args):
            nonlocal calls
            calls+=1
            if calls>=2: raise OSError(errno.ENOSPC,'injected disk full')
            return real(*args)
        with patch('flowdown.engine.checkpoint',side_effect=injected):
            id=self.add(connections=1,expected_hash=SHA); row=self.wait(id)
        self.assertEqual(row['state'],'error'); self.assertIn('Insufficient disk space',row['error'])
        self.assertEqual(row['retry_count'],0); self.assertFalse((self.root/'download.bin').exists())
        self.assertTrue(list(self.root.glob('.flowdown-*/*.json')))
        self.server.requested.clear(); self.engine.resume(id); row=self.wait(id)
        self.assertEqual(row['state'],'completed',row['error']); self.assertEqual((self.root/'download.bin').read_bytes(),DATA)
        self.assertTrue(any(r[3] and r[1]>0 for r in self.server.requested))
    def test_publish_failure_no_overwrite_and_retry(self):
        with patch('flowdown.engine.os.link',side_effect=OSError(errno.ENOSPC,'injected disk full')):
            id=self.add(expected_hash=SHA); row=self.wait(id)
        self.assertEqual(row['state'],'error'); self.assertIn('Insufficient disk space',row['error']); self.assertIsNotNone(row['publish_hash'])
        self.assertFalse((self.root/'download.bin').exists()); self.assertTrue(list(self.root.glob('.flowdown-*/final.tmp')))
        self.engine.resume(id); row=self.wait(id); self.assertEqual(row['state'],'completed',row['error'])
        self.assertEqual((self.root/'download.bin').read_bytes(),DATA)
    def test_staging_hardlink_never_truncates_other_file(self):
        id=self.add(expected_hash=SHA,start=False); row=self.engine._get(id)
        work=self.engine._workdir(row); work.mkdir(); other=self.root/'keep.bin'; other.write_bytes(b'preserve me')
        os.link(other,work/'final.tmp'); self.engine.resume(id); row=self.wait(id)
        self.assertEqual(row['state'],'completed',row['error']); self.assertEqual(other.read_bytes(),b'preserve me')
        self.assertEqual((self.root/'download.bin').read_bytes(),DATA)
    def test_real_128_mib_parallel_file(self):
        block=bytes(range(256))*4096; total=128*len(block)
        sha=hashlib.sha256()
        for _ in range(128):sha.update(block)
        digest=sha.hexdigest()
        class LargeHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                m=re.fullmatch(r'bytes=(\d+)-(\d+)',self.headers.get('Range',''))
                a,b=map(int,m.groups()) if m else (0,total-1)
                if not 0<=a<=b<total:self.send_error(416);return
                self.send_response(206 if m else 200);self.send_header('ETag','"large-v1"')
                if m:self.send_header('Content-Range',f'bytes {a}-{b}/{total}')
                self.send_header('Content-Length',str(b-a+1));self.end_headers()
                try:
                    while a<=b:
                        offset=a%len(block);n=min(b-a+1,len(block)-offset);self.wfile.write(block[offset:offset+n]);a+=n
                except (BrokenPipeError,ConnectionResetError):pass
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),LargeHandler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            target=self.root/'large.bin';id=self.engine.add(f'http://127.0.0.1:{server.server_port}/large',target,connections=4,expected_hash=digest)
            row=self.wait(id,timeout=90);self.assertEqual(row['state'],'completed',row['error']);self.assertEqual(eng.file_digest(target),(total,digest))
            self.assertFalse(list(self.root.glob('.flowdown-*')))
        finally:server.shutdown();server.server_close();thread.join()

if __name__=='__main__':unittest.main()
