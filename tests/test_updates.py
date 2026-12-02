"""Release discovery and local update preferences."""
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from flowdown.engine import Engine
from flowdown.updates import MAX_RESPONSE, RELEASES_API, check_release, select_release


def published(tag, *, draft=False, prerelease=False):
    return {
        'tag_name': tag, 'draft': draft, 'prerelease': prerelease,
        'html_url': 'https://example.invalid/untrusted',
    }


class UpdateTests(unittest.TestCase):
    def test_latest_release_and_opt_in_preview_channel(self):
        entries = [
            published('v0.9.0-beta.2', prerelease=True),
            published('v1.0.0', draft=True),
            published('v0.9.0-beta.10', prerelease=True),
            published('v0.8.1'),
            published('v99.0.0/../../untrusted'),
            published('v90.0.0-beta.1'),
        ]
        preview = select_release(entries, '0.8.0', preview=True)
        self.assertEqual(preview.tag, 'v0.9.0-beta.10')
        self.assertEqual(preview.url, 'https://github.com/vietvanai/vietfetch/releases/tag/v0.9.0-beta.10')
        self.assertEqual(select_release(entries, '0.8.0', preview=False).tag, 'v0.8.1')
        self.assertIsNone(select_release(entries, '0.9.0', preview=True))

    def test_same_version_stable_supersedes_beta(self):
        entries = [published('v0.9.0'), published('v0.9.0-beta.2', prerelease=True)]
        self.assertEqual(select_release(entries, '0.9.0-beta.1', True).tag, 'v0.9.0')

    def test_only_trusted_endpoint_and_bounded_response(self):
        opener = Mock()
        opener.open.return_value = io.BytesIO(json.dumps([published('v0.8.1')]).encode())
        with patch('flowdown.updates.build_opener', return_value=opener):
            self.assertEqual(check_release('0.8.0').tag, 'v0.8.1')
            request = opener.open.call_args.args[0]
            self.assertEqual(request.full_url, RELEASES_API)
            self.assertNotIn('Authorization', request.headers)
            opener.open.return_value = io.BytesIO(b' ' * (MAX_RESPONSE + 1))
            with self.assertRaisesRegex(ValueError, 'too large'):
                check_release('0.8.0')

    def test_preference_is_disabled_for_legacy_data_and_persists(self):
        with TemporaryDirectory() as tmp:
            library = Path(tmp)/'library'
            first = Engine(library)
            try:
                self.assertFalse(first.automatic_update_check())
                first.set_automatic_update_check(True)
            finally:
                first.close()
            second = Engine(library)
            try:
                self.assertTrue(second.automatic_update_check())
                second.set_automatic_update_check(False)
                self.assertFalse(second.automatic_update_check())
            finally:
                second.close()
