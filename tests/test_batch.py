import tempfile
import unittest
from pathlib import Path
from flowdown.batch import expand_urls, preview_batch
from flowdown.engine import DownloadError

class TestBatch(unittest.TestCase):
    def test_numbered_expansion(self):
        self.assertEqual(expand_urls('https://example.org/file[01-03].zip'),[f'https://example.org/file{i:02}.zip' for i in range(1,4)])
    def test_no_duplicate_urls(self):
        self.assertEqual(len(expand_urls('https://example.org/a\nhttps://example.org/a')),1)
    def test_bounds(self):
        for value in ('https://example.org/file[1-101].zip','https://example.org/file[3-1].zip','https://example.org/[1-2]/[1-2].zip','ftp://example.org/a'):
            self.assertRaises(DownloadError,expand_urls,value)
    def test_existing_and_reserved_names(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); (folder/'a.zip').write_bytes(b'existing')
            jobs=preview_batch('https://example.org/a.zip\nhttps://example.net/a.zip',folder,[folder/'a (2).zip'])
            self.assertEqual([p.name for _,p in jobs],['a (3).zip','a (4).zip']); self.assertEqual((folder/'a.zip').read_bytes(),b'existing')

    def test_reserved_destination_through_folder_alias(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            folder = root/'actual'
            folder.mkdir()
            alias = root/'alias'
            try:
                alias.symlink_to(folder, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest('Directory symlinks unavailable')
            jobs = preview_batch('https://example.org/a.zip', folder, [alias/'a.zip'])
            self.assertEqual(jobs[0][1], folder.resolve()/'a (2).zip')
