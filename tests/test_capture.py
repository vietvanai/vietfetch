import os
import queue
import threading
import unittest
from unittest.mock import Mock
from flowdown.browser_bridge import BrowserBridge, Capture, decode, request
from flowdown.engine import DownloadError


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.bridge = BrowserBridge.__new__(BrowserBridge)
        self.bridge.stop = threading.Event()
        self.bridge.inbox = queue.Queue(2)
        self.bridge.token = 'test'
        self.bridge.slots = threading.BoundedSemaphore(1)
        self.msg = dict(v=1,action='capture',url='https://example.org/file#frag',name='tệp.zip')

    def offer(self):
        return self.bridge._handle(dict(token='test',request=dict(self.msg)))

    def test_commit_only_after_acceptance(self):
        item = self.offer()
        self.assertIsInstance(item,Capture)
        self.assertEqual(item.url,'https://example.org/file')
        self.assertIs(self.bridge.take(),item)
        self.assertEqual(self.offer()['code'],'busy')
        with self.assertRaises(DownloadError):
            item.commit(Mock(side_effect=DownloadError('invalid input')))
        self.assertTrue(item.pending())
        add = Mock(return_value='new-id')
        self.assertEqual(item.commit(add),'new-id')
        self.assertIsNone(item.commit(add))
        add.assert_called_once()
        conn = Mock()
        self.bridge._wait_capture(conn,item)
        self.assertEqual(decode(conn.send_bytes.call_args.args[0]),dict(ok=True,code='accepted'))
        self.assertIsInstance(self.offer(),Capture)

    def test_decline_and_expiry(self):
        for cause in ('cancel','timeout','disconnect','close'):
            item = self.offer()
            if cause == 'cancel': item.decline()
            if cause == 'timeout': item.deadline = 0
            if cause == 'close': self.bridge.stop.set()
            conn = Mock()
            conn.poll.return_value = True
            self.bridge._wait_capture(conn,item)
            self.assertEqual(decode(conn.send_bytes.call_args.args[0])['code'],'declined')
            self.assertIsNone(self.bridge.take())
            add = Mock()
            self.assertIsNone(item.commit(add))
            add.assert_not_called()

    def test_inputs(self):
        for fields in (dict(name='../app'),dict(name='C:\\file'),dict(url='file:///secret'),
                       dict(name='a\nfile'),dict(url='https://user:pass@example.org'),
                       dict(cookie='x'),dict(name='x'*161)):
            with self.assertRaises((ValueError,DownloadError)):
                request(dict(self.msg,**fields))

    @unittest.skipUnless(os.name == 'posix', 'POSIX native host pipes')
    def test_browser_eof_revokes_offer_before_host_process_exits(self):
        from concurrent.futures import ThreadPoolExecutor
        from io import BytesIO
        from multiprocessing.connection import Listener, Client
        from unittest.mock import patch
        from flowdown.native_host import write_message, serve

        b = self.bridge
        b.family = 'AF_INET'
        with Listener(('127.0.0.1',0),family=b.family) as listener:
            b.listener = listener
            descriptor = dict(family=b.family,address=listener.address,token=b.token)
            worker = threading.Thread(target=b._serve,daemon=True)
            worker.start()
            try:
                read, write = os.pipe()
                with patch('flowdown.browser_bridge._descriptor',return_value=descriptor), \
                     ThreadPoolExecutor(1) as pool, os.fdopen(read,'rb') as source:
                    with os.fdopen(write,'wb') as browser:
                        write_message(browser,self.msg)
                        output = BytesIO()
                        result = pool.submit(serve,source,output,None)
                        item = b.inbox.get(timeout=3)
                        self.assertTrue(item.pending())
                    result.result(timeout=3)
                    self.assertEqual(output.getvalue(), b'')
                    self.assertTrue(item.done.wait(3))
                    self.assertIsNone(item.commit(lambda: 'unexpected'))
            finally:
                b.stop.set()
                with Client(listener.address,family=b.family):
                    pass
                worker.join(timeout=2)

    def test_native_host_waits_without_blocking_ping(self):
        # Exercise framed native messaging and real concurrent connections using
        # a test-only loopback listener. Production transports remain unchanged.
        from concurrent.futures import ThreadPoolExecutor
        from io import BytesIO
        from multiprocessing.connection import Listener, Client
        from unittest.mock import patch
        from flowdown.native_host import read_message, write_message, serve

        def host(message):
            source, out = BytesIO(), BytesIO()
            write_message(source,message)
            source.seek(0)
            serve(source,out,None)
            out.seek(0)
            return read_message(out)

        b = self.bridge
        b.family = 'AF_INET'
        with Listener(('127.0.0.1',0),family=b.family) as listener:
            b.listener = listener
            descriptor = dict(family=b.family,address=listener.address,token=b.token)
            worker = threading.Thread(target=b._serve,daemon=True)
            worker.start()
            try:
                with patch('flowdown.browser_bridge._descriptor',return_value=descriptor), ThreadPoolExecutor(1) as pool:
                    result = pool.submit(host,self.msg)
                    item = b.inbox.get(timeout=3)
                    try:
                        self.assertFalse(result.done())
                        self.assertEqual(host(dict(v=1,action='ping'))['code'],'ready')
                        item.commit(lambda: 'id')
                        self.assertEqual(result.result(timeout=3)['code'],'accepted')
                    finally:
                        item.decline()
            finally:
                b.stop.set()
                with Client(listener.address,family=b.family):
                    pass
                worker.join(timeout=2)
