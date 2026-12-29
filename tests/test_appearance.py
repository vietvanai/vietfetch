import tempfile
import unittest
from pathlib import Path
from flowdown.engine import Engine, DownloadError


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.engine = Engine(self.path)
        self.addCleanup(lambda: self.engine.close())

    def test_restart_and_partial_change(self):
        self.assertEqual(self.engine.appearance(), ('vi', 'light'))
        self.engine.save_appearance(lang='en')
        self.engine.save_appearance(theme='dark')
        self.engine.close()
        self.engine = Engine(self.path)
        self.assertEqual(self.engine.appearance(), ('en', 'dark'))
        self.engine.save_appearance(lang='vi')
        self.assertEqual(self.engine.appearance(), ('vi', 'dark'))

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            self.engine.save_appearance(lang='en', theme='invalid')
        self.assertEqual(self.engine.appearance(), ('vi', 'light'))

    def test_read_only(self):
        self.engine.db.execute('PRAGMA query_only = ON')
        try:
            with self.assertRaises(DownloadError):
                self.engine.save_appearance(theme='dark')
        finally:
            self.engine.db.execute('PRAGMA query_only = OFF')
        self.assertEqual(self.engine.appearance(), ('vi', 'light'))
