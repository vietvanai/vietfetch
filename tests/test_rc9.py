"""RC9 video recovery, source privacy and stale dialog protection."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from flowdown import video, video_recovery
from flowdown.engine import Engine, DownloadError


class RecoveryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.engine = Engine(self.root / 'library')
        self.addCleanup(self.engine.close)
        dispatch = patch.object(self.engine, '_dispatch')
        self.dispatch = dispatch.start()
        self.addCleanup(dispatch.stop)
        self.task = self.engine.add('https://youtu.be/VfDemo12345?si=hidden', self.root / 'my-file.mp4',
                                    start=False, video_height=720, speed_limit=16384)
        self.engine._set(self.task, state='error', mode='single', error=video.SIGN_IN, queue_name='one')
        self.row = self.engine._get(self.task)
        self.dispatch.reset_mock()

    def retry(self, height=480):
        self.engine.resume(self.task, checked_video=('VfDemo12345', self.row['updated'], height))

    def test_retry_reuses_the_task_and_folder(self):
        self.assertTrue(video_recovery.can_review(self.engine, self.row))
        self.retry()
        self.dispatch.assert_called_once_with()
        result, = self.engine.list()
        for field in ('id', 'target', 'queue_name', 'speed_limit', 'source_digest'):
            self.assertEqual(result[field], self.row[field])
        self.assertEqual((result['state'], result['error'], result['video_height']), ('queued', None, 480))
        with self.assertRaises(DownloadError):
            self.retry()
        self.dispatch.assert_called_once_with()

    def test_no_replay_after_source_changes(self):
        self.engine.urls[self.task] = 'https://youtu.be/VfDemo54321'
        with self.assertRaises(DownloadError):
            self.retry()
        self.dispatch.assert_not_called()
        self.assertEqual(self.engine._get(self.task), self.row)

    def test_no_replay_after_limit_edit_or_pause(self):
        with patch('flowdown.engine.time.time', return_value=self.row['updated'] + 1):
            self.engine._set(self.task, speed_limit=32768)
        with self.assertRaises(DownloadError):
            self.retry()
        self.engine._set(self.task, state='paused')
        self.row = self.engine._get(self.task)
        with self.assertRaises(DownloadError):
            self.retry()
        self.dispatch.assert_not_called()

    def test_no_overwrite_on_recheck(self):
        dest = Path(self.row['target'])
        dest.write_bytes(b'keep')
        with self.assertRaises(DownloadError):
            self.retry()
        self.assertEqual(dest.read_bytes(), b'keep')
        self.dispatch.assert_not_called()

    def test_invalid_ceiling_and_missing_source(self):
        for h in (True, -1, 777, 720.0, None):
            with self.assertRaises(DownloadError):
                self.retry(h)
        self.engine.urls.clear()
        self.assertFalse(video_recovery.can_review(self.engine, self.row))
        with self.assertRaises(DownloadError):
            self.retry()
        self.dispatch.assert_not_called()

    def test_only_known_video_errors(self):
        for error in (video.LIMIT, video.PRIVATE, video.PROTECTED, video.VERIFY,
                      video.NETWORK + ' Retry budget exhausted or server requested a long delay.'):
            self.assertTrue(video_recovery.can_review(self.engine, dict(self.row, error=error)))
        self.assertFalse(video_recovery.can_review(self.engine, dict(self.row, error='Disk full')))
        self.assertFalse(video_recovery.can_review(self.engine, dict(self.row, mode='ranged')))
        self.engine.urls[self.task] = 'https://example.org/video.mp4'
        self.assertFalse(video_recovery.can_review(self.engine, self.row))

    def test_support_text_omits_private_fields_and_unknown_errors(self):
        note = video_recovery.summary(self.row)
        self.assertIn('sign_in', note)
        self.assertIn('720p', note)
        self.assertNotIn('my-file', note)
        self.assertNotIn('VfDemo12345', note)
        self.assertNotIn('https', note)
        note = video_recovery.summary(dict(self.row, error='?token=hidden', video_height='hidden',
                                           downloaded='hidden'))
        self.assertNotIn('hidden', note)
        self.assertIn('unknown', note)
