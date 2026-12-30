"""Exercise local format preferences, interruption and independent media checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import MagicMock, patch
import subprocess

from flowdown import video, smoke
from flowdown.engine import DownloadError, Paused, TransientError
from flowdown.video_compare import best_under, rows_for

KEY='VfDemo12345'
MB=1024**2


class VideoRC8(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.fmt=dict(format_id='18',protocol='https',url='https://example.org/v',ext='mp4',
                      vcodec='avc1',height=720,acodec='aac',filesize=MB)

    def test_preference_uses_the_actual_selection(self):
        values=[video.Variant(360,None,False),video.Variant(696,40*MB,True),
                video.Variant(720,60*MB,False),video.Variant(1080,100*MB,True),
                video.Variant(480,50*MB,True)]
        rows=rows_for(video.Inspection('',tuple(values)))
        self.assertEqual(list(rows),[1080,720,480,360])
        self.assertEqual(best_under(rows,100),1080)
        self.assertEqual(best_under(rows,60),720)
        self.assertEqual(best_under(rows,50),480)
        self.assertIsNone(best_under(rows,49))
        self.assertEqual(best_under(rows_for(video.Inspection('',(values[1],))),40),720)

    def test_unknown_sizes_do_not_crash_or_win(self):
        for size in [0,-1,None,False,'1',float('inf'),float('nan'),2**53,10**1000]:
            v=video.variants([dict(self.fmt,filesize=size)],True)[0]
            self.assertIsNone(v.size)
            self.assertIsNone(best_under({v.height:v},100))

    def extract(self,side_effect,stop=None):
        with patch.object(video,'import_module') as module,patch.object(video,'converter',return_value='ffmpeg'):
            client=module.return_value.YoutubeDL
            client.return_value.__enter__.return_value.extract_info.side_effect=side_effect
            return video.download(KEY,self.root,lambda *_:None,stop or Event(),720)

    def test_retry_is_limited_to_transient_network_failures(self):
        for error in ['connection reset by peer','HTTP Error 503','timed out']:
            with self.assertRaises(TransientError) as err:
                self.extract(RuntimeError(error+'?secret=hidden'))
            self.assertEqual(str(err.exception),video.NETWORK)
        for error,expected in [('Unable to download webpage: HTTP Error 403',video.REFUSED),
                               ('HTTP Error 429',video.REFUSED),('sign in to confirm',video.SIGN_IN),
                               ('Private video',video.PRIVATE),('DRM protected',video.PROTECTED)]:
            with self.assertRaises(DownloadError) as err:
                self.extract(RuntimeError(error))
            self.assertNotIsInstance(err.exception,TransientError)
            self.assertEqual(str(err.exception),expected)
        self.assertFalse(list(self.root.iterdir()))

    def test_insufficient_disk_space_fails_before_transfer(self):
        def client(opts):
            api=MagicMock()
            def extract(url,download):
                next(opts['format']({'formats':[self.fmt]}))
                self.fail('no free space')
            api.__enter__.return_value.extract_info.side_effect=extract
            return api
        with patch.object(video,'import_module',return_value=MagicMock(YoutubeDL=client)),patch(
             'flowdown.engine.require_space',side_effect=DownloadError('full')) as space:
            with self.assertRaisesRegex(DownloadError,'full'):
                video.download(KEY,self.root,lambda *_:None,Event())
            space.assert_called_once_with(self.root,2*MB)
        self.assertFalse(list(self.root.iterdir()))

    def test_already_paused_never_extracts(self):
        stop=Event()
        stop.set()
        with self.assertRaises(Paused):
            self.extract(AssertionError('unexpected extraction'),stop)

    def test_installed_report_handles_sign_in_without_leaks(self):
        with patch('importlib.import_module',return_value=MagicMock(__version__='test')),patch.object(
                video,'download',side_effect=DownloadError(video.SIGN_IN)):
            result=smoke.check_youtube(self.root,'ffmpeg')
        self.assertEqual(result['status'],'sign_in')
        self.assertFalse(result['full_decode'])
        self.assertEqual(result['bytes'],0)
        self.assertFalse(list(self.root.iterdir()))

    def test_installed_report_needs_full_decode(self):
        def download(key,folder,progress,stop,height):
            path=folder/'video.part'
            path.write_bytes(b'test')
            progress(4,4)
            return path
        with patch('importlib.import_module',return_value=MagicMock(__version__='test')),patch.object(
                video,'download',side_effect=download),patch.object(subprocess,'run') as run:
            run.side_effect=subprocess.CalledProcessError(1,'ffmpeg')
            failed=smoke.check_youtube(self.root,'ffmpeg')
            self.assertEqual(failed['status'],'decode_failed')
            self.assertFalse(failed['full_decode'])
            run.side_effect=None
            passed=smoke.check_youtube(self.root,'ffmpeg')
            args=run.call_args.args[0]
            self.assertIn('0:a:0',args)
            self.assertIn('0:V:0',args)
            self.assertNotIn('-t',args)
            self.assertEqual(passed['bytes'],4)
            self.assertEqual(len(passed['sha256']),64)
            self.assertTrue(passed['full_decode'])
        self.assertFalse(list(self.root.iterdir()))
