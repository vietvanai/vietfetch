from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from flowdown.batch import category_dir, preview_batch
from flowdown.engine import Engine, DownloadError


class SelectionTests(unittest.TestCase):
    def test_scope_and_empty_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = Engine(root)
            try:
                with patch.object(engine, '_dispatch'):
                    ids = [engine.add('https://example.org/a', root / str(i), start=False) for i in range(3)]
                    self.assertEqual(engine.selected_action([], 'resume')['changed'], 0)
                    engine.set_queue(ids[2], 'group', 1)
                    selected = [ids[2],ids[0],ids[0]]
                    self.assertEqual(engine.selected_action(selected, 'resume')['changed'], 2)
                    self.assertEqual(engine._get(ids[1])['state'], 'paused')
                    self.assertEqual(engine.selected_action(ids[:2], 'pause')['changed'], 1)
                    self.assertEqual(engine._get(ids[2])['state'], 'queued')
            finally:
                engine.close()

    def test_categories_and_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            text = 'https://example.org/book.PDF?x=1\nhttps://example.org/z/book.PDF\nhttps://example.org/a.zip'
            jobs = preview_batch(text, root, [root/'Tài liệu'/'book.PDF'], organized=True)
            self.assertEqual([p.name for _,p in jobs], ['book (2).PDF','book (3).PDF','a.zip'])
            self.assertEqual(jobs[2][1].parent,root/'Tệp nén')
            self.assertFalse(list(root.iterdir()))
            self.assertEqual(category_dir(root, 'book.PDF', True), jobs[0][1].parent)
            self.assertTrue(all(p.parent == root for _,p in preview_batch(text,root)))

    def test_category_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try:
                (root/'Video').symlink_to(root, target_is_directory=True)
            except OSError:
                self.skipTest('Directory links unavailable')
            with self.assertRaises(DownloadError):
                category_dir(root, 'a.mp4', True)
