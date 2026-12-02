"""Regression coverage for opt-in handling of download source URLs."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from flowdown.engine import DownloadError, Engine
from flowdown.vault import SourceVault, VaultUnavailable

TOKEN = 'vietfetch-test-' + uuid4().hex
URL = 'https://example.invalid/download?token=' + TOKEN


class MemoryKeyring:
    def __init__(self):
        self.entries = {}

    def set_password(self, service, user, secret):
        self.entries[service, user] = secret

    def get_password(self, service, user):
        return self.entries.get((service, user))

    def delete_password(self, service, user):
        del self.entries[service, user]


class VaultTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.folder = Path(workspace.name)
        self.keyring = MemoryKeyring()
        self.open_engine()

    def open_engine(self):
        self.engine = Engine(self.folder/'library')
        self.engine.vault._backend = self.keyring
        self.addCleanup(self.engine.close)

    def test_saved_url_requires_explicit_resume_after_restart(self):
        id = self.engine.add(URL, self.folder/'sample.zip', start=False)
        self.assertIsNone(self.engine.vault.read(id))
        self.engine.remember_source(id)
        self.assertEqual(self.engine.vault.read(id), URL)
        self.engine.close()
        for file in (self.folder/'library').glob('library.sqlite3*'):
            self.assertNotIn(TOKEN.encode(), file.read_bytes())
        self.open_engine()
        self.assertEqual(self.engine._get(id)['state'], 'needs_link')
        self.assertFalse(self.engine.has_source(id))
        with patch.object(self.engine, '_dispatch'):
            self.engine.resume_from_vault(id)
            self.assertEqual(self.engine.urls[id], URL)
            self.assertNotIn(TOKEN, self.engine._get(id)['origin'])
        self.engine.remove(id)
        self.assertIsNone(self.engine.vault.read(id))

    def test_missing_vault_item_clears_pending_reference(self):
        id = self.engine.add(URL, self.folder/'sample.zip', start=False)
        self.engine.remember_source(id)
        self.engine.vault.delete(id)
        with self.assertRaisesRegex(DownloadError, 'saved source is missing'):
            self.engine.resume_from_vault(id)
        self.assertFalse(self.engine._get(id)['saved_source'])

    def test_errors_do_not_disclose_source(self):
        id = self.engine.add(URL, self.folder/'sample.zip', start=False)
        with patch.object(self.keyring, 'set_password', side_effect=ValueError(URL)):
            with self.assertRaises(VaultUnavailable) as error:
                self.engine.remember_source(id)
        self.assertNotIn(TOKEN, str(error.exception))
        self.engine.remove(id)
        self.assertFalse(self.keyring.entries)


@unittest.skipUnless(
    sys.platform in ('win32', 'darwin') and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted',
    'Requires a disposable Windows or macOS runner with an OS vault',
)
class NativeVaultTests(unittest.TestCase):
    def test_real_os_vault_round_trip_and_removal(self):
        id = uuid4().hex
        vault = SourceVault()
        self.addCleanup(vault.delete, id)
        vault.save(id, URL)
        self.assertTrue(vault.read(id) == URL)
        vault.delete(id)
        self.assertIsNone(vault.read(id))
