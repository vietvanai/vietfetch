import json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from tools.package_native import VERSION, binaries, build_msi, digest, require_smoke, write_checksums

class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.dist=Path(self.temp.name)
        self.target='win32';self.arch='AMD64'
        self.app,self.host=binaries(self.dist,self.target)
        for binary in (self.app,self.host):
            binary.parent.mkdir(parents=True,exist_ok=True);binary.write_bytes(binary.name.encode())
        self.build={'build_id':'test-id','architecture':self.arch,'platform':self.target,'version':VERSION}
        self.smoke={'build_id':'test-id','architecture':self.arch,'version':VERSION,'ok':True,'host_invalid_frame':'PASS','app_sha256':digest(self.app),'host_sha256':digest(self.host)}
        self.save()
    def tearDown(self):self.temp.cleanup()
    def save(self):
        (self.dist/'build-provenance.json').write_text(json.dumps(self.build),encoding='utf-8')
        (self.dist/'native-smoke-report.json').write_text(json.dumps(self.smoke),encoding='utf-8')
    def test_matching_smoke(self): self.assertEqual(require_smoke(self.dist,self.target,self.arch),self.smoke)
    def test_stale_smoke(self):
        self.smoke['build_id']='old';self.save()
        with self.assertRaises(RuntimeError):require_smoke(self.dist,self.target,self.arch)
    def test_failed_host(self):
        self.smoke['host_invalid_frame']='FAIL';self.save()
        with self.assertRaises(RuntimeError):require_smoke(self.dist,self.target,self.arch)
    def test_changed_binary(self):
        self.app.write_bytes(b'changed')
        with self.assertRaises(RuntimeError):require_smoke(self.dist,self.target,self.arch)
    def test_wrong_arch(self):
        with self.assertRaises(RuntimeError):require_smoke(self.dist,self.target,'ARM64')
    def test_checksums(self):
        out=self.dist/'out';out.mkdir();p=out/'preview.zip';p.write_bytes(b'test')
        write_checksums(out)
        self.assertEqual((out/'SHA256SUMS.txt').read_text(),f'{digest(p)}  preview.zip\n')
    def test_mac_bundle_paths(self):
        app,host=binaries(self.dist,'darwin');self.assertEqual(app,self.dist/'VietFetch.app/Contents/MacOS/VietFetch');self.assertEqual(host,self.dist/'VietFetchHost/VietFetchHost')


class MsiPackagingTests(unittest.TestCase):
    def test_requires_wix(self):
        with patch('tools.package_native.shutil.which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'WiX CLI not found'):
                build_msi(Path('payload'), Path('output'))

    def test_requires_msi_output_and_removes_debug_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / 'staged payload'
            out = Path(tmp) / 'output'
            stage.mkdir()
            out.mkdir()
            with patch('tools.package_native.shutil.which', return_value='wix.exe'):
                with patch('tools.package_native.subprocess.run'):
                    with self.assertRaisesRegex(RuntimeError, 'expected MSI'):
                        build_msi(stage, out)

                def compile_msi(command, *, check):
                    self.assertTrue(check)
                    self.assertIn(f'payload={stage}', command)
                    msi = Path(command[command.index('-out') + 1])
                    msi.write_bytes(b'installer')
                    msi.with_suffix('.wixpdb').write_bytes(b'debug')

                with patch('tools.package_native.subprocess.run', side_effect=compile_msi):
                    build_msi(stage, out)
            self.assertEqual([p.suffix for p in out.iterdir()], ['.msi'])
