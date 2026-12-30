import datetime
import http.server
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch,MagicMock
from flowdown.app import default_order
from flowdown.engine import Engine, suggested_name,validate_url
from flowdown import video

class RC3(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.e = Engine(self.root/'db')
        self.addCleanup(self.e.close)

    def wait(self,key):
        for i in range(250):
            row = self.e._get(key)
            if row['state'] in ('completed','error','needs_link'):
                return row
            time.sleep(.02)
        self.fail('timeout')

    def test_http(self):
        paths = []
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                paths.append(self.path)
                if self.path=='/refuse' and self.headers.get('Range'):
                    self.send_error(400)
                    return
                if paths.count('/once')>1:
                    self.send_error(410)
                    return
                self.send_response(200)
                self.send_header('Content-Length','5')
                self.end_headers()
                self.wfile.write(b'hello')
        server = http.server.HTTPServer(('127.0.0.1',0),Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for name in ('refuse','once'):
            key = self.e.add(f'http://127.0.0.1:{server.server_port}/'+name,self.root/name)
            self.assertEqual(self.wait(key)['state'],'completed')
            self.assertEqual((self.root/name).read_bytes(),b'hello')
            self.assertEqual(self.e.completed_events(),[key])
        self.assertEqual(paths,['/refuse','/refuse','/once'])
        self.assertEqual(validate_url('https://x/tệp?x=a%20b'),'https://x/t%E1%BB%87p?x=a%20b')

    def test_queue(self):
        with patch.object(self.e,'_dispatch'):
            a,b,c = [self.e.add('https://example.org/'+n,self.root/n) for n in 'abc']
            # Coarse Windows clock can assign the same timestamp to all three.
            for key in (a,b,c):
                self.e._set(key,created=100)
            self.assertEqual([x['id'] for x in default_order(self.e.list(),'queued')],[a,b,c])
            self.e._set(c,priority=1)
            self.assertTrue(self.e.move_queued(b,a))
            self.assertFalse(self.e.move_queued(c,b))
            self.assertEqual([x['id'] for x in default_order(self.e.list(),'queued')],[c,b,a])
            self.e._set(a,state='paused')
            self.assertFalse(self.e.move_queued(a,b))

    def test_history(self):
        t = datetime.datetime(2026,12,28,15,2)
        self.e.traffic.receive(101,t.timestamp())
        self.e.traffic.receive(53,t.timestamp())
        self.e.traffic.receive(8,t.timestamp()+1)
        for period in ('day','week','month'):
            rows,_ = self.e.traffic_report(period,t.date())
            self.assertEqual([row[1:] for row in rows if row[1]],[(162,2,154,0)])
            self.e.traffic.flush(True)

    def test_video(self):
        key='VfDemo12345'
        url='https://www.youtube.com/watch?v='+key+'&list=some'
        self.assertEqual(suggested_name(url),'YouTube-'+key+'.mp4')
        self.assertEqual(video.video_id('https://youtu.be/'+key),key)
        self.assertEqual(video.video_id('https://m.youtube.com/shorts/'+key),key)
        self.assertIsNone(video.video_id('https://youtube.com.example.org/watch?v='+key))
        payload = b'\0\0\0\x18ftypmp42'+b'0'*50
        def fake(options):
            client=MagicMock()
            def extract(url,download):
                self.assertTrue(download)
                self.assertNotIn('list=',url)
                Path(options['outtmpl']).write_bytes(payload)
                return dict(id=key,filesize=len(payload))
            client.__enter__.return_value.extract_info.side_effect=extract
            return client
        with patch('flowdown.video.import_module',return_value=MagicMock(YoutubeDL=fake)), patch('flowdown.video.converter',return_value=None):
            row=self.wait(self.e.add(url,self.root/'clip.mp4'))
            self.assertEqual(row['state'],'completed',row['error'])
            self.assertEqual((self.root/'clip.mp4').read_bytes(),payload)
            payload=b'<html>'+b'error'*100
            self.assertEqual(self.wait(self.e.add(url,self.root/'bad.mp4'))['state'],'error')
            self.assertFalse((self.root/'bad.mp4').exists())
