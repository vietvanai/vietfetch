"""RC7 public video checks. No external media or user profiles."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from flowdown import video
from flowdown.browser_bridge import (BrowserBridge, forward, lookup_video, request, video_reply)
from flowdown.engine import DownloadError

KEY = 'VfDemo12345'
QUERY = dict(v=1, action='video_info', id=KEY)


class VideoQueries(unittest.TestCase):
    def test_only_a_single_id(self):
        self.assertEqual(request(QUERY), QUERY)
        for wrong in [dict(QUERY, id=key) for key in (True, [], KEY+'\n', KEY+'?list=secret',
                       'https://youtube.com', 'á'+KEY[1:])] + [
                       dict(QUERY, url='https://example.org'), dict(QUERY, height=720), dict(QUERY, cookie='no')]:
            with self.assertRaises(ValueError):
                request(wrong)

    def test_only_resolution_and_size_leave_desktop(self):
        info = video.Inspection('Do not transmit', (
            video.Variant(1080, 15000, True), video.Variant(700, None, True),
            video.Variant(690, 9100, True), video.Variant(360, 3900, False)))
        with patch.object(video,'inspect_video',return_value=info):
            self.assertEqual(lookup_video(KEY),dict(ok=True,code='formats',variants=[
                dict(height=1080,size=15000),dict(height=700,size=None),dict(height=360,size=3900)]))
        for exc,code in [(DownloadError(video.PRIVATE),'private'), (DownloadError(video.SIGN_IN),'sign_in'),
                         (Exception('secret URL'),'no_formats'), (DownloadError('private path'),'no_formats')]:
            with patch.object(video,'inspect_video',side_effect=exc):
                self.assertEqual(lookup_video(KEY),dict(ok=False,code=code))

    def test_filter_replies(self):
        ok = dict(height=720, size=500)
        for rows in [None,[],[None],[ok,ok],[dict(ok,size=-1)],[dict(ok,height=True)],
                     [dict(ok,size=2**53)], [dict(ok,height=2222)]]:
            self.assertEqual(video_reply(dict(code='formats',variants=rows))['code'],'unavailable')
        self.assertEqual(video_reply(dict(code='formats',title='hidden',variants=[dict(ok,url='hidden')])),
                         dict(ok=True,code='formats',variants=[ok]))
        self.assertEqual(video_reply(dict(code='queued')),dict(ok=False,code='unavailable'))

    def test_vertical_quality_and_stream_metadata(self):
        primary=dict(url='https://example.org/v',protocol='https',ext='mp4',format_id='v',
                     width=720,height=1280,vcodec='avc1',acodec='none',filesize=1100)
        audio=dict(primary,format_id='a',ext='m4a',height=None,vcodec='none',acodec='aac',filesize=900)
        formats=[primary,audio,dict(primary,width=2160,height=3840,has_drm=True)]
        self.assertEqual(video.variants(formats,True),(video.Variant(720,2000,True),))
        self.assertEqual(next(video.selection(720,True)({'formats':formats}))['height'],1280)
        with self.assertRaises(DownloadError):
            next(video.selection(480,True)({'formats':formats}))
        self.assertEqual(video.resolution(dict(primary,width=2160,height=3840)),2160)
        self.assertEqual(video.resolution(dict(primary,width=None)),1280)
        calls=[]
        def fake(options):
            client=MagicMock()
            def extract(url,download):
                next(options['format']({'formats':formats}))
                for item in formats[:2]:
                    options['progress_hooks'][0](dict(status='finished',filename=item['format_id'],
                        downloaded_bytes=item['filesize'],total_bytes=item['filesize']))
                Path(options['outtmpl']).write_bytes(b'0000ftyp'+b'x'*50)
                return dict(id=KEY,requested_formats=formats[:2])
            client.__enter__.return_value.extract_info.side_effect=extract
            return client
        with tempfile.TemporaryDirectory() as tmp, patch.object(video,'converter',return_value='ffmpeg'),patch.object(
                video,'import_module',return_value=MagicMock(YoutubeDL=fake)),patch.object(video,'process_media'):
            video.download(KEY,Path(tmp),lambda n,total:calls.append((n,total)),threading.Event(),720)
        self.assertEqual(calls,[(1100,2000),(2000,2000)])

    def test_overlay_parity(self):
        browser=Path(__file__).resolve().parents[1]/'browser'
        self.assertEqual((browser/'chromium/video.js').read_bytes(),(browser/'firefox/video.js').read_bytes())


class BridgeQuery(unittest.TestCase):
    def test_lookup_does_not_create_jobs_or_block_other_requests(self):
        entered=threading.Event()
        release=threading.Event()
        def check(key):
            entered.set()
            release.wait(8)
            return video.Inspection('private title',(video.Variant(480,1000,False),))
        with tempfile.TemporaryDirectory() as folder,patch.object(video,'inspect_video',side_effect=check):
            bridge=BrowserBridge(folder)
            answers=[]
            worker=threading.Thread(target=lambda:answers.append(forward(folder,QUERY)))
            try:
                worker.start()
                self.assertTrue(entered.wait(4))
                self.assertEqual(forward(folder,dict(v=1,action='ping'))['code'],'ready')
                self.assertIsNone(bridge.take())
            finally:
                release.set()
                worker.join(6)
                bridge.close()
            self.assertEqual(answers,[dict(code='formats',ok=True,variants=[dict(height=480,size=1000)])])


class NativeLookup(unittest.TestCase):
    def test_framed_lookup_and_capacity(self):
        # Use a local test-only transport on Linux hosts without Unix sockets.
        from concurrent.futures import ThreadPoolExecutor
        from io import BytesIO
        from multiprocessing.connection import Client, Listener
        from flowdown.native_host import read_message, write_message, serve
        import queue
        import secrets

        def host(msg):
            source, out = BytesIO(), BytesIO()
            write_message(source,msg)
            source.seek(0)
            serve(source,out,None)
            out.seek(0)
            return read_message(out)

        bridge=BrowserBridge.__new__(BrowserBridge)
        bridge.stop=threading.Event()
        bridge.inbox=queue.Queue(1)
        bridge.lookups=threading.BoundedSemaphore(1)
        bridge.token=secrets.token_hex(32)
        bridge.family='AF_INET'
        entered, release=threading.Event(), threading.Event()

        def inspect(key):
            entered.set()
            release.wait(6)
            return video.Inspection('title',(video.Variant(720,64000,True),))

        with Listener(('127.0.0.1',0),family=bridge.family) as listener:
            bridge.listener=listener
            descriptor=dict(address=listener.address,family=bridge.family,token=bridge.token)
            thread=threading.Thread(target=bridge._serve,daemon=True)
            thread.start()
            try:
                with patch('flowdown.browser_bridge._descriptor',return_value=descriptor), \
                     patch.object(video,'inspect_video',side_effect=inspect), ThreadPoolExecutor(1) as pool:
                    pending=pool.submit(host,QUERY)
                    try:
                        self.assertTrue(entered.wait(3))
                        self.assertEqual(host(QUERY)['code'],'busy')
                        self.assertEqual(host(dict(v=1,action='ping'))['code'],'ready')
                        self.assertIsNone(bridge.take())
                    finally:
                        release.set()
                    self.assertEqual(pending.result(timeout=4),dict(ok=True,code='formats',
                                     variants=[dict(height=720,size=64000)]))
            finally:
                bridge.stop.set()
                with Client(listener.address,family=bridge.family):
                    pass
                thread.join(timeout=2)
