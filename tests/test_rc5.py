import unittest
from pathlib import Path
from threading import Event
from tempfile import TemporaryDirectory
from unittest.mock import patch, MagicMock
from flowdown import video
from flowdown.engine import DownloadError, Paused, source_key
from flowdown.messages import diagnostic

class VideoRC5(unittest.TestCase):
    def setUp(self):
        self.v=dict(url='https://example.org/m',format_id='a',height=720,protocol='https',ext='mp4',
                    vcodec='h264',acodec='none',filesize=12000)
        self.audio=dict(self.v,format_id='b',height=None,vcodec='none',acodec='opus',ext='webm',filesize=1520)

    def test_formats(self):
        f=self.v
        combined=dict(f,format_id='both',acodec='aac')
        audio=self.audio
        hls=dict(combined,format_id='hls',height=480,protocol='m3u8_native')
        self.assertEqual(video.variants([f,audio,hls],True),
                         (video.Variant(720,13520,True),video.Variant(480,12000,False)))
        self.assertEqual(video.variants([f,audio,hls],False),())
        self.assertEqual(video.plans([combined,f,audio],True)[0],(combined,))
        self.assertEqual(video.plans([f,dict(audio,ext='m4a',acodec='aac'),audio],True)[0][1]['ext'],'m4a')
        self.assertEqual(next(video.selection(480,True)({'formats':[hls,combined]}))['format_id'],'hls')
        with self.assertRaisesRegex(DownloadError,'resolution'):
            next(video.selection(360,True)({'formats':[hls,combined]}))
        self.assertFalse(video.plans([f,dict(audio,has_drm=True),dict(hls,url='http://example.org/x')],True))
        self.assertFalse(video.plans([dict(combined,has_drm=True),dict(combined,url='file:///tmp/x')],True))

    def test_blocked_reason_and_privacy(self):
        for cause,reason in [('Sign in to confirm',video.SIGN_IN),('Video unavailable',video.GONE),
                             ('Private video',video.PRIVATE),('HTTP Error 403',video.REFUSED),
                             ('timed out',video.NETWORK),('DRM protected',video.PROTECTED)]:
            value=video.failure(ValueError(cause+'?token=EXAMPLE'))
            self.assertEqual(value,reason)
            self.assertNotIn('EXAMPLE',diagnostic(value,'vi'))
            self.assertNotIn('Không thể thực hiện thao tác',diagnostic(value,'vi'))
        for info in ({'is_live':True},{'has_drm':True},{'availability':'subscriber_only'}):
            with self.assertRaises(DownloadError):
                video.allowed(info)

    def test_names_and_source(self):
        key='VfDemo12345'
        one=source_key('https://www.youtube.com/watch?v='+key+'&t=14')
        self.assertEqual(one,source_key('https://youtu.be/'+key+'?si=abc'))
        self.assertEqual(one,source_key('https://youtube.com/shorts/'+key))
        self.assertNotEqual(one,source_key('https://youtube.com/shorts/VfDemo12346'))
        self.assertNotEqual(source_key('https://example.org/x?t=1'),source_key('https://example.org/x?t=2'))
        self.assertEqual(video.title_name('CON',key),'_CON.mp4')
        self.assertEqual(video.title_name('../a|b',key),'_a_b.mp4')
        self.assertLess(len(video.title_name('ắ'*500,key).encode()),150)
        self.assertNotIn(chr(0x202e),video.title_name('abc'+chr(0x202e),key))

    def test_invalid_tracks_never_published(self):
        key='VfDemo12345'
        def fake(opts):
            api=MagicMock()
            def extract(url,download):
                Path(opts['outtmpl']).write_bytes(b'0000ftyp'+b'x'*40)
                return dict(id=key,filesize=48)
            api.__enter__.return_value.extract_info.side_effect=extract
            return api
        with TemporaryDirectory() as tmp, patch.object(video,'converter',return_value='ffmpeg'),patch.object(
                video,'import_module',return_value=MagicMock(YoutubeDL=fake)),patch.object(
                video,'process_media',side_effect=DownloadError(video.VERIFY)):
            with self.assertRaisesRegex(DownloadError,'unreadable'):
                video.download(key,Path(tmp),lambda *_:None,Event())
            self.assertEqual(list(Path(tmp).iterdir()),[])
        stop=Event()
        stop.set()
        with self.assertRaises(Paused):
            video.process_media('ffmpeg',Path('never'),stop)
