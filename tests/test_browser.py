"""Native handoff and registration contract; no network downloads."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from multiprocessing.connection import Client
from flowdown.browser_bridge import BrowserBridge, HOST, MAX_FRAME, MAX_PENDING, SESSION, decode, encode, forward, request
from flowdown.native_host import read_message, serve, write_message
from tools.register_browser import BROWSERS, extension_id, location, main as register_browser, manifest, verify_existing

ROOT = Path(__file__).resolve().parents[1]
PING = {'v':1,'action':'ping'}
URL = 'https://example.invalid/files/a.zip?token=TEST-NOT-A-CREDENTIAL'
OFFER = {'v':1,'action':'offer','url':URL}


def frame(value):
    output=io.BytesIO();write_message(output,value);return output.getvalue()


class ProtocolTests(unittest.TestCase):
    def test_frame_unicode_bytes(self):
        val={'v':1,'action':'offer','url':'https://example.invalid/tệp.zip'}
        data=frame(val);self.assertEqual(struct.unpack('=I',data[:4])[0],len(data)-4)
        self.assertEqual(read_message(io.BytesIO(data)),val)
    def test_malformed_frames(self):
        invalid=[b'', b'\x00\x00', struct.pack('=I',0), struct.pack('=I',MAX_FRAME+1), struct.pack('=I',5)+b'{}', struct.pack('=I',1)+b'\xff', struct.pack('=I',1)+b'{']
        with tempfile.TemporaryDirectory() as d:
            for data in invalid:
                with self.subTest(data=data[:10]):
                    out=io.BytesIO();serve(io.BytesIO(data),out,d)
                    self.assertEqual(read_message(io.BytesIO(out.getvalue())),{'ok':False,'code':'invalid_request'})
    def test_duplicate_and_deep_json(self):
        for data in [b'{"v":1,"v":2}', b'['*2000+b']'*2000]:
            with self.assertRaises(ValueError):decode(data)
    def test_schema_and_url_validation(self):
        invalid=[None, [],{'v':True,'action':'ping'}, {'v':2,'action':'ping'}, {'v':1,'action':'ping','url':URL}, {'v':1,'action':'execute'}, dict(OFFER,cookie='forbidden'),dict(OFFER,path='/tmp/out'),dict(OFFER,url='file:///etc/passwd'),dict(OFFER,url='javascript:alert(1)'),dict(OFFER,url='https://name:secret@example.invalid/a'),dict(OFFER,url='https://example.invalid/a\n'),dict(OFFER,url='https://example.invalid/'+('x'*8192)),dict(OFFER,url=42)]
        with tempfile.TemporaryDirectory() as d:
            for msg in invalid:
                with self.subTest(msg=str(msg)[:120]):self.assertEqual(forward(d,msg)['code'],'invalid_request')
        self.assertEqual(request(dict(OFFER,url=URL+'#fragment'))['url'],URL)


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name);self.bridge=BrowserBridge(self.folder)
    def tearDown(self):self.bridge.close();self.tmp.cleanup()
    def test_ready_and_offer_no_disk_url(self):
        self.assertEqual(forward(self.folder,PING)['code'],'ready')
        self.assertEqual(forward(self.folder,OFFER)['code'],'queued');self.assertEqual(self.bridge.take(),URL);self.assertIsNone(self.bridge.take())
        self.assertNotIn(URL.encode(),(self.folder/SESSION).read_bytes())
        if os.name!='nt':self.assertEqual((self.folder/SESSION).stat().st_mode&0o777,0o600)
    def test_wrong_token_never_enqueues(self):
        with Client(self.bridge.address,family=self.bridge.family) as conn:
            conn.send_bytes(encode({'token':'0'*64,'request':OFFER}));self.assertTrue(conn.poll(2));self.assertEqual(decode(conn.recv_bytes(MAX_FRAME))['code'],'unauthorized')
        self.assertIsNone(self.bridge.take())
    def test_full_queue_backpressure(self):
        for i in range(MAX_PENDING):self.assertEqual(forward(self.folder,dict(OFFER,url=URL+str(i)))['code'],'queued')
        self.assertEqual(forward(self.folder,OFFER)['code'],'busy')
        self.assertEqual(self.bridge.take(),URL+'0');self.assertEqual(forward(self.folder,OFFER)['code'],'queued')
    def test_disable_discards_pending_and_rotates(self):
        self.assertEqual(forward(self.folder,OFFER)['code'],'queued');old=self.bridge.token;self.bridge.close()
        self.assertFalse((self.folder/SESSION).exists());self.assertIsNone(self.bridge.take());self.assertEqual(forward(self.folder,PING)['code'],'unavailable')
        self.bridge=BrowserBridge(self.folder);self.assertNotEqual(old,self.bridge.token);self.assertIsNone(self.bridge.take());self.assertEqual(forward(self.folder,PING)['code'],'ready')
    def test_real_native_stdio_process(self):
        # Redirect the host's default library to a fresh directory, not the user's real library.
        root=self.folder/'host-test';root.mkdir();env=dict(os.environ,HOME=str(root),XDG_DATA_HOME=str(root),LOCALAPPDATA=str(root),USERPROFILE=str(root))
        if sys.platform=='darwin':data=root/'Library'/'Application Support'/'FlowDown'
        else:data=root/'FlowDown'
        data.mkdir(parents=True)
        with_bridge=BrowserBridge(data)
        try:
            result=subprocess.run([sys.executable,str(ROOT/'launch_host.py')],input=frame(OFFER),capture_output=True,env=env,cwd=str(root),timeout=10,check=True)
            self.assertEqual(result.stderr,b'');self.assertEqual(read_message(io.BytesIO(result.stdout)),{'ok':True,'code':'queued'});self.assertEqual(with_bridge.take(),URL)
        finally:with_bridge.close()
    @unittest.skipIf(os.name=='nt','POSIX mode check')
    def test_descriptor_permissions(self):
        p=self.folder/SESSION;p.chmod(0o644)
        try:self.assertEqual(forward(self.folder,PING)['code'],'unavailable')
        finally:p.chmod(0o600)
    def test_malformed_ipc_does_not_kill_service(self):
        with Client(self.bridge.address,family=self.bridge.family) as conn:
            conn.send_bytes(b'['*2000+b']'*2000);self.assertTrue(conn.poll(2));self.assertEqual(decode(conn.recv_bytes(MAX_FRAME))['code'],'invalid_request')
        self.assertEqual(forward(self.folder,PING)['code'],'ready')


class RegistrationTests(unittest.TestCase):
    def test_exact_browser_permissions(self):
        for kind in ('chromium','firefox'):
            m=json.loads((ROOT/'browser'/kind/'manifest.json').read_text(encoding='utf-8'))
            expected = {'contextMenus', 'nativeMessaging', 'activeTab', 'storage'}
            if kind == 'chromium': expected.add('scripting')
            self.assertEqual(set(m['permissions']), expected);self.assertNotIn('host_permissions',m);self.assertEqual(m['content_scripts'],[{
                'matches':['https://www.youtube.com/*','https://m.youtube.com/*','https://youtube.com/*'],
                'js':['video.js'],'run_at':'document_idle'}]);self.assertNotIn('externally_connectable',m)
            sites=['https://*/*','http://*/*']
            self.assertEqual(m.get('optional_permissions'), ['downloads']+([] if kind=='chromium' else sites))
            self.assertEqual(m.get('optional_host_permissions',[]), sites if kind=='chromium' else [])
            self.assertTrue((ROOT/'browser'/kind/'popup.js').is_file())
    def test_manifest_encoding_is_independent_of_system_locale(self):
        from unittest.mock import patch
        read_text = Path.read_text
        def legacy_read(path, encoding=None, **kwargs):
            return read_text(path, encoding=encoding or 'cp1252', **kwargs)
        with patch.object(Path, 'read_text', legacy_read):
            self.assertEqual(extension_id('firefox'), 'handoff@vietfetch.local')
            self.assertEqual(extension_id('chrome'), 'ckkboiobggcfgonlichhndcgfjoghban')

    @unittest.skipIf(os.name == "nt", "POSIX home directory semantics")
    def test_shared_mac_registration(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder, patch.object(sys, 'platform', 'darwin'), \
             patch.dict(os.environ, {'HOME':folder}), redirect_stdout(io.StringIO()):
            path, _ = location('brave')
            self.assertEqual(path, location('chrome')[0])
            self.assertIn('Google/Chrome/NativeMessagingHosts', str(path))
            def apply(browser, *flags):
                self.assertEqual(register_browser([browser,'--apply',*flags], installed_host=Path(sys.executable)), 0)
            for first, second in [('brave','chrome'), ('chrome','brave')]:
                apply(first)
                original = path.read_bytes()
                apply(second)
                apply(first,'--remove')
                self.assertEqual(path.read_bytes(),original)
                apply(second,'--remove')
                self.assertFalse(path.exists())
            path.write_bytes(original)
            apply('brave')
            apply('brave','--remove')
            self.assertTrue(path.exists())
            apply('chrome','--remove')
            self.assertFalse(path.exists())

    def test_allowlist_and_paths(self):
        for browser in BROWSERS:
            m=manifest(browser,Path('/preview/host'));self.assertEqual(m['name'],HOST);self.assertEqual(m['type'],'stdio')
            if browser=='firefox':self.assertEqual(m['allowed_extensions'],[extension_id(browser)]);self.assertNotIn('allowed_origins',m)
            else:self.assertEqual(m['allowed_origins'],['chrome-extension://'+extension_id(browser)+'/'])
            win,reg=location(browser,'win32',data='/isolated');self.assertTrue(reg.endswith('NativeMessagingHosts\\'+HOST));self.assertEqual(win.name,HOST+'.json')
            mac,reg=location(browser,'darwin',home='/isolated');self.assertIsNone(reg);self.assertEqual(mac.parent.name,'NativeMessagingHosts')
        with self.assertRaises(ValueError):manifest('chrome',Path('/host'),'*')
    def test_packaged_host_previews_its_own_path_without_writing(self):
        current_host = Path(sys.executable)
        with io.StringIO() as stdout, redirect_stdout(stdout):
            self.assertEqual(register_browser(['chrome'], installed_host=current_host), 0)
            preview = json.loads(stdout.getvalue())
        self.assertFalse(preview['apply'])
        self.assertEqual(preview['content'], manifest('chrome', current_host.resolve()))

    def test_conflicting_registration(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'host.json';m=manifest('chrome',Path('/preview/host'));self.assertFalse(verify_existing(p,m));p.write_text(json.dumps(m));self.assertTrue(verify_existing(p,m))
            with self.assertRaises(ValueError):verify_existing(p,manifest('chrome',Path('/other/host')))
            self.assertEqual(json.loads(p.read_text()),m)
    @unittest.skipIf(os.name=='nt','Registry mutation intentionally not exercised by automatic tests')
    def test_isolated_registration_preview_apply_remove(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);env=dict(os.environ,HOME=str(root),XDG_DATA_HOME=str(root/'data'),XDG_CONFIG_HOME=str(root/'config'))
            cmd=[sys.executable,str(ROOT/'tools/register_browser.py'),'chromium']
            result=subprocess.run(cmd,env=env,capture_output=True,text=True,check=True,timeout=10);p=Path(json.loads(result.stdout)['manifest']);self.assertFalse(p.exists());self.assertTrue(p.is_relative_to(root))
            subprocess.run(cmd+['--apply'],env=env,capture_output=True,check=True,timeout=10);self.assertTrue(p.exists());m=json.loads(p.read_text());self.assertTrue(Path(m['path']).is_file());self.assertTrue(os.access(m['path'],os.X_OK))
            subprocess.run(cmd+['--apply','--remove'],env=env,capture_output=True,check=True,timeout=10);self.assertFalse(p.exists())

@unittest.skipIf(os.name=='nt','Unix stream framing only')
class DeadlineTests(unittest.TestCase):
    def test_partial_header_and_body_do_not_block_next_client(self):
        import socket, time
        for partial in (b'\x00\x00',struct.pack('!i',50)+b'{'):
            with self.subTest(partial=partial), tempfile.TemporaryDirectory() as d:
                bridge=BrowserBridge(d)
                try:
                    with socket.socket(socket.AF_UNIX) as sock:
                        sock.connect(bridge.address);sock.sendall(partial);t=time.monotonic()
                        self.assertEqual(forward(d,PING)['code'],'ready')
                        self.assertLess(time.monotonic()-t,1.9);self.assertIsNone(bridge.take())
                finally:bridge.close()
    def test_reject_extended_and_oversize_frames(self):
        import socket
        with tempfile.TemporaryDirectory() as d:
            bridge=BrowserBridge(d)
            try:
                for size in (-1,MAX_FRAME+1,0):
                    with socket.socket(socket.AF_UNIX) as sock:
                        sock.connect(bridge.address);sock.sendall(struct.pack('!i',size))
                        self.assertEqual(forward(d,PING)['code'],'ready')
            finally:bridge.close()
