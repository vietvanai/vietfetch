"""Check notices in the actual portable/DMG/MSI stage and the EXE map."""
import tempfile
import unittest
from pathlib import Path

from tools.package_native import ROOT, VERSION, copy_stage


class Distribution(unittest.TestCase):
    def test_portable_stage_and_exe_include_notices(self):
        with tempfile.TemporaryDirectory() as temp:
            dist = Path(temp) / 'dist'
            stage = Path(temp) / 'out'
            stage.mkdir()
            for folder in ('VietFetch', 'VietFetchHost', 'browser-integration'):
                (dist / folder).mkdir(parents=True)
            for name in ('RELEASE_CHECKLIST.md', 'native-smoke-report.json', 'build-provenance.json'):
                (dist / name).touch()
            copy_stage(dist, stage, ROOT, 'win32')
            exe = (ROOT / 'packaging/windows/VietFetch.iss').read_text(encoding='utf-8')
            for name in ('LICENSE', 'NOTICE.md'):
                self.assertEqual((stage / name).read_bytes(), (ROOT / name).read_bytes())
                self.assertIn('Source: "..\\..\\' + name + '"; DestDir: "{app}"', exe)
            header = (stage / 'PREVIEW_NOTICE.txt').read_text(encoding='utf-8').splitlines()[0]
            self.assertIn(VERSION, header)
            self.assertIn('PREVIEW', header)
