import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch,MagicMock
from flowdown import video,wake
from flowdown.engine import Engine,DownloadError


class RC4(TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.engine=Engine(self.root/'db')
        self.addCleanup(self.engine.close)
        self.url='https://www.youtube.com/watch?v=VfDemo12345'

    def test_height(self):
        key=self.engine.add(self.url,self.root/'demo.mp4',video_height=720,start=False)
        self.assertEqual(self.engine._get(key)['video_height'],720)
        with self.assertRaises(DownloadError):
            self.engine.add(self.url,self.root/'other.mp4',video_height=999,start=False)
        self.assertIn('[height<=720]',video.selection(720,True))
        self.assertIn('+bestaudio',video.selection(720,True))
        self.assertNotIn('+',video.selection(0,False))

    def test_detect(self):
        f=dict(protocol='https',ext='mp4',vcodec='avc1',acodec='none',height=1080)
        items=[f,dict(f,height=360,acodec='aac'),dict(f,height=720,has_drm=True),
               dict(f,ext='m4a',height=None,acodec='aac',vcodec='none')]
        self.assertEqual(video.available(items,True),[1080,360])
        self.assertEqual(video.available(items,False),[360])
        with patch.object(video,'import_module') as imp,patch.object(video,'converter',return_value='ffmpeg'):
            api=imp.return_value.YoutubeDL.return_value.__enter__.return_value
            api.extract_info.return_value={'id':'VfDemo12345','title':'Test','formats':items}
            self.assertEqual(video.inspect_video('VfDemo12345'),('Test',[1080,360]))
            api.extract_info.assert_called_once_with(self.url,download=False)
            api.extract_info.side_effect=ValueError('Sign in to confirm')
            with self.assertRaisesRegex(DownloadError,'sign-in'):
                video.inspect_video('VfDemo12345')

    def test_launch(self):
        data=self.engine.data_dir
        self.engine.save_startup_options(False,True)
        self.assertFalse(wake.enabled(data))
        self.engine.browser_option('browser_wake',True)
        self.assertTrue(wake.enabled(data))
        app=self.root/'safe.exe'
        app.write_bytes(b'fixture')
        with patch.object(wake.sys,'frozen',True,create=True),patch.object(wake.sys,'platform','darwin'),patch.object(
             wake,'app_path',return_value=app),patch.object(wake.subprocess,'Popen') as start,patch.object(
             wake,'forward',side_effect=[{'code':'unavailable'},{'code':'ready'}]):
            wake.start_if_needed(data,{'v':1,'action':'ping'})
            wake.start_if_needed(data,{'v':1,'action':'offer','url':'file:///secret'})
            start.assert_not_called()
            wake.start_if_needed(data,{'v':1,'action':'offer','url':self.url})
            self.assertEqual(start.call_args.args[0],[str(app),'--browser-wake'])
        self.engine.save_startup_options(False,False)
        self.assertFalse(wake.enabled(data))
