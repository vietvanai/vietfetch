import queue
import threading
import unittest
from flowdown import video
from flowdown.browser_bridge import BrowserBridge, VideoOffer, request


class VideoOffers(unittest.TestCase):
    def setUp(self):
        self.offer=dict(v=1,action='offer',url='https://www.youtube.com/watch?v=VfDemo12345')

    def test_only_canonical_video_accepts_height(self):
        for height in [None,0,True,'720',720.0,-1,721,9999,[],{}]:
            with self.assertRaises(ValueError):
                request(dict(self.offer,height=height))
        for url in [self.offer['url']+'&list=a', self.offer['url']+'\n',
                    'https://example.com/watch?v=VfDemo12345',None,self.offer['url'][:-1]+'ê']:
            with self.assertRaises(ValueError):
                request(dict(self.offer,url=url,height=720))
        with self.assertRaises(ValueError):
            request(dict(self.offer,height=720,name='file.mp4'))

    def test_dispatch_keeps_legacy_shape(self):
        bridge=BrowserBridge.__new__(BrowserBridge)
        bridge.stop=threading.Event()
        bridge.inbox=queue.Queue(1)
        bridge.token='test'
        for height in (0,*video.HEIGHTS):
            msg=dict(self.offer,height=height) if height else self.offer
            self.assertEqual(request(request(msg)),msg)
            envelope={'token':bridge.token,'request':msg}
            self.assertEqual(bridge._handle(envelope)['code'],'queued')
            self.assertEqual(bridge._handle(envelope)['code'],'busy')
            url=self.offer['url']
            self.assertEqual(bridge.take(),VideoOffer(url,height) if height else url)

    def test_vp9_requires_audio_and_converter(self):
        picture=dict(format_id='v',ext='webm',url='https://example.org/v',protocol='https',
                     height=720,vcodec='vp9',acodec='none')
        sound=dict(picture,format_id='a',vcodec='none',acodec='opus',height=None)
        self.assertFalse(video.plans([picture],True))
        self.assertFalse(video.plans([picture,sound],False))
        for bad in (dict(picture,vcodec='vp8'),dict(picture,has_drm=True),dict(picture,acodec='opus')):
            self.assertFalse(video.plans([bad,sound],True))
        self.assertEqual(video.plans([picture,sound],True),[(picture,sound)])
        mp4=dict(picture,ext='mp4',vcodec='avc1')
        self.assertEqual(video.plans([mp4,picture,sound],True),[(mp4,sound)])
        choice=next(video.selection(720,True)({'formats':[picture,sound]}))
        self.assertEqual((choice['ext'],choice['format_id']),('mp4','v+a'))
