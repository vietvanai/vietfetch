"""Brand upgrade checks (standard library, no display required)."""
import json, os, struct, tempfile, unittest, xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from flowdown.app import app_data, ASSETS
from flowdown import __version__
from vietfetch import __version__ as public_version
from flowdown.engine import Engine

class BrandTests(unittest.TestCase):
    def test_version_alias(self):
        self.assertEqual(__version__, '0.9.0'); self.assertEqual(public_version,__version__)
    def test_browser_versions(self):
        for family in ('chromium', 'firefox'):
            path = Path(__file__).resolve().parents[1]/'browser'/family/'manifest.json'
            self.assertEqual(json.loads(path.read_text(encoding='utf-8'))['version'], __version__)
    def test_legacy_storage_locations(self):
        for osname, env, expected in [('win32',{'LOCALAPPDATA':'/tmp/local'},Path('/tmp/local/FlowDown')),('linux',{'XDG_DATA_HOME':'/tmp/data'},Path('/tmp/data/FlowDown')),('darwin',{},Path.home()/'Library/Application Support/FlowDown')]:
            with patch('flowdown.app.sys.platform',osname),patch.dict(os.environ,env):
                self.assertEqual(app_data(),expected)
    def test_legacy_checkpoint_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); e=Engine(root/'library')
            try:
                item=e.add('https://example.test/file',root/'target.bin',start=False)
                row=e.list()[0]
                self.assertEqual(row['id'],item)
                self.assertEqual(e._workdir(row),root.resolve()/('.flowdown-'+item))
            finally:e.close()
    def test_png_dimensions(self):
        for name,size in [('lockup-light.png',(168,40)),('lockup-dark.png',(168,40)),('icon-32.png',(32,32)),('icon-64.png',(64,64))]:
            data=(ASSETS/name).read_bytes();self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n');self.assertEqual(struct.unpack('>II',data[16:24]),size)
    def test_windows_icon_contains_sizes(self):
        data=(ASSETS/'VietFetch.ico').read_bytes();a,b,count=struct.unpack('<HHH',data[:6]);self.assertEqual((a,b,count),(0,1,7))
        sizes=[]
        for i in range(count):
            w,h,_,_,_,_,length,offset=struct.unpack('<BBBBHHII',data[6+16*i:22+16*i]);sizes.append((w or 256,h or 256));self.assertEqual(data[offset:offset+8],b'\x89PNG\r\n\x1a\n');self.assertLessEqual(offset+length,len(data))
        self.assertEqual(sizes,[(s,s) for s in (16,24,32,48,64,128,256)])
    def test_macos_icon_source(self):
        data = (ASSETS.parents[1]/'branding/icons/icon-1024.png').read_bytes()
        self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(struct.unpack('>II', data[16:24]), (1024, 1024))
    def test_vector_masters_outlined(self):
        masters=ASSETS.parents[1]/'branding'/'masters'
        for p in masters.glob('*.svg'):
            tags={e.tag.rsplit('}',1)[-1] for e in ET.parse(p).iter()};self.assertTrue('path' in tags); self.assertFalse({'text','image','filter','mask'} & tags,p.name)
