import os
from pathlib import Path
import plistlib
import queue
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from flowdown import login
from flowdown.batch import preview_batch
from flowdown.browser_bridge import BrowserBridge, request
from flowdown.engine import Engine, DownloadError
from test_engine import Server, DATA, SHA


class Startup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_linux_entry_roundtrip_and_conflict(self):
        with patch.object(login.sys,'platform','linux'), patch.dict(os.environ,{'XDG_CONFIG_HOME':str(self.root)}):
            folder = self.root/'Thư viện 100%'
            with patch.object(login,'arguments',return_value=['/opt/VietFetch','--data-dir',str(folder)]):
                self.assertFalse(login.configure(folder))
                login.configure(folder,True)
                self.assertTrue(login.configure(folder))
                path = self.root/'autostart/vietfetch.desktop'
                self.assertIn('100%%',path.read_text())
                login.configure(folder,False)
                self.assertFalse(path.exists())
                path.write_text('another entry')
                with self.assertRaises(OSError): login.configure(folder,False)
                self.assertEqual(path.read_text(),'another entry')

    def test_platform_arguments(self):
        args = ['C:/Program Files/VietFetch.exe','--data-dir','C:/My Library']
        with patch.object(login.sys,'platform','win32'):
            self.assertEqual(login.registration(args)[1],'"C:/Program Files/VietFetch.exe" --data-dir "C:/My Library"')
        with patch.object(login.sys,'platform','darwin'):
            data = plistlib.loads(login.registration(args)[1])
            self.assertEqual(data['ProgramArguments'],args)
            self.assertTrue(data['RunAtLoad'])

    def test_batch_review(self):
        links = ['https://example.org/[1-9].zip', 'https://example.org/b.pdf']
        msg = dict(v=1,action='offer_many',urls=links+[links[0]])
        bridge = BrowserBridge.__new__(BrowserBridge)
        bridge.stop = threading.Event()
        bridge.token = 'test'
        bridge.inbox = queue.Queue(1)
        self.assertEqual(bridge._handle(dict(token='test',request=msg))['code'],'queued')
        self.assertEqual(bridge.take(),links)
        self.assertEqual(len(preview_batch('\n'.join(links),self.root,literal=True)),2)
        for values in ([],links*51,links+['file:///private'],['https://example.org/'+'a'*6000]*3):
            with self.assertRaises((ValueError,DownloadError)):
                request(dict(msg,urls=values))

    def test_restore_only_consented_and_eligible(self):
        path = self.root/'state'
        e = Engine(path)
        vault = Mock()
        e.vault = vault
        url = 'https://example.org/a?token=private'
        try:
            self.assertEqual(e.startup_options(),(False,False))
            e.save_startup_options(True,True)
            ids = [e.add(url, self.root/str(i),start=False) for i in range(8)]
            for key in ids[:-1]: e.remember_source(key)
            for key in ids[1:]: e._set(key,state='scheduled',scheduled_at=time.time()+3600)
            e._set(ids[2],mode='single',downloaded=3)
            e._set(ids[3],state='error')
            e._set(ids[4],scheduled_at=time.time()-400,stop_at=time.time()-60)
            e._set(ids[5],scheduled_at=time.time()-400,stop_at=time.time()-60,repeat_days=1)
            e._set(ids[6],vault_digest='stale')
        finally:
            e.close()
        e = Engine(path)
        self.addCleanup(e.close)
        e.vault = vault
        vault.read.return_value = url
        self.assertEqual(e.startup_options(),(True,True))
        self.assertEqual(e.restore_queue(),(2,3))
        self.assertEqual(e.restore_queue(),(0,0))
        self.assertEqual(set(e.urls),{ids[1],ids[5]})
        self.assertGreater(e._get(ids[5])['scheduled_at'],time.time())
        self.assertNotIn('token=private',str(e.list()))

    def test_locked_vault(self):
        e = Engine(self.root)
        try:
            e.save_startup_options(True,False)
            e.vault = Mock()
            key = e.add('https://example.org/a',self.root/'a',start=False)
            e.remember_source(key)
            e.schedule(key,time.time()+60)
        finally:
            e.close()
        e = Engine(self.root)
        self.addCleanup(e.close)
        e.vault = Mock()
        e.vault.read.side_effect = ValueError('locked')
        self.assertEqual(e.restore_queue(),(0,1))
        self.assertFalse(e.has_source(key))

    def test_real_restart_segmented(self):
        server = Server()
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_port}/slow'
        path = self.root/'download.bin'
        e = Engine(self.root)
        try:
            e.save_startup_options(True,False)
            e.vault = Mock()
            key = e.add(url,path,expected_hash=SHA,connections=1)
            e.remember_source(key)
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                row = e.list()[0]
                progress = row['downloaded']
                if progress >= 200000 or row['state'] in ('error', 'completed'):
                    break
                time.sleep(.01)
            self.assertGreaterEqual(progress, 200000, row['state'])
            self.assertLess(progress, len(DATA))
        finally:
            e.close()
        e = Engine(self.root)
        self.addCleanup(e.close)
        e.vault = Mock()
        e.vault.read.return_value = url
        self.assertEqual(e.restore_queue(),(1,0))
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            row = e.list()[0]
            if row['state'] in ('completed', 'error', 'needs_link'):
                break
            time.sleep(.02)
        self.assertEqual(row['state'], 'completed', row['error'])
        self.assertEqual(path.read_bytes(),DATA)
        self.assertTrue(any(start > 0 for _,start,_,_ in server.requested))
