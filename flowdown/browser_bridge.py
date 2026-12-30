"""Session-scoped native handoff. No network listener, pickle, or URL persistence.

The OS account is the security boundary: other processes under the same user
can inspect user files. The capability is random, rotated each session and
never written to the download database. Desktop consent is still required.
"""
from __future__ import annotations
from dataclasses import dataclass
import hmac
import json
import os
import queue
import re
import secrets
import shutil
import socket
import struct
import time
import stat
import tempfile
import threading
from multiprocessing.connection import Client, Listener, wait
from pathlib import Path
from .engine import DownloadError, validate_url

HOST = 'com.vietfetch.handoff'
SESSION = 'browser-session.json'
MAX_FRAME = 16384
MAX_URL = 8192
MAX_PENDING = 8


def response(code):
    return {'ok': code in ('ready', 'queued', 'accepted'), 'code': code}


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def decode(data):
    if not 0 < len(data) <= MAX_FRAME:
        raise ValueError('Invalid frame size')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate key')
            result[key] = value
        return result
    try:
        value = json.loads(data.decode('utf-8'), object_pairs_hook=unique)
    except RecursionError as exc:
        raise ValueError('JSON nesting too deep') from exc
    pending = [(value, 0)]
    while pending:
        item, depth = pending.pop()
        if depth > 12:
            raise ValueError('JSON nesting too deep')
        if isinstance(item, dict):
            pending.extend((child, depth + 1) for child in item.values())
        elif isinstance(item, list):
            pending.extend((child, depth + 1) for child in item)
    return value


@dataclass(frozen=True)
class VideoOffer:
    url: str
    height: int


def request(value):
    if type(value) is not dict or type(value.get('v')) is not int or value['v'] != 1:
        raise ValueError('Invalid version')
    action = value.get('action')
    if action == 'ping' and set(value) == {'v', 'action'}:
        return value
    if action == 'video_info' and set(value) == {'v', 'action', 'id'}:
        if type(value['id']) is not str or not re.fullmatch(r'[a-zA-Z0-9_-]{11}', value['id']):
            raise ValueError('Invalid video ID')
        return dict(value)
    if action == 'capture' and set(value) == {'v','action','url','name'}:
        name = value['name']
        if (type(name) is not str or len(name) > 160 or '/' in name or '\\' in name
                or any(ord(c)<32 or ord(c)==127 for c in name)):
            raise ValueError('Invalid filename')
        value['url'] = request({'v':1, 'action':'offer', 'url':value['url']})['url']
        return value
    if action == 'offer_many':
        if (set(value) != {'v','action','urls'} or type(value['urls']) is not list
                or not 1 <= len(value['urls']) <= 100 or len(encode(value)) > MAX_FRAME-512):
            raise ValueError('Invalid request')
        urls = [request({'v':1,'action':'offer','url':url})['url'] for url in value['urls']]
        return {'v':1, 'action':'offer_many', 'urls':list(dict.fromkeys(urls))}
    if action=='offer' and set(value)=={'v','action','url','height'}:
        from .video import HEIGHTS
        url,height=value['url'],value['height']
        if (type(height) is not int or height not in HEIGHTS or type(url) is not str or
                not re.fullmatch(r'https://www\.youtube\.com/watch\?v=[\w-]{11}',url,re.ASCII)):
            raise ValueError('Invalid video offer')
        return dict(value)
    if action != 'offer' or set(value) != {'v', 'action', 'url'} or type(value['url']) is not str:
        raise ValueError('Invalid request')
    url = value['url']
    if not 0 < len(url.encode('utf-8')) <= MAX_URL or any(ord(c) < 32 or ord(c) == 127 for c in url):
        raise ValueError('Invalid URL')
    return {'v': 1, 'action': 'offer', 'url': validate_url(url)}


def _private_json(path, data):
    # A fresh, mode-0600 file replaces the old descriptor atomically.
    fd, temp = tempfile.mkstemp(prefix='.browser-session-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(encode(data))
            out.flush()
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _descriptor(data_dir):
    path = Path(data_dir) / SESSION
    if path.is_symlink():
        raise ValueError('Invalid session')
    with path.open('rb') as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 4096:
            raise ValueError('Invalid session')
        if os.name != 'nt' and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError('Insecure session')
        d = decode(file.read(4096))
    if type(d) is not dict or set(d) != {'v', 'family', 'address', 'token'} or d['v'] != 1:
        raise ValueError('Invalid session')
    if type(d['token']) is not str or not re.fullmatch('[0-9a-f]{64}', d['token']):
        raise ValueError('Invalid session')
    address = d['address']
    if not isinstance(address, str):
        raise ValueError('Invalid session')
    if os.name == 'nt':
        if d['family'] != 'AF_PIPE' or not re.fullmatch(r'\\\\\.\\pipe\\VietFetch-[0-9a-f]{32}', address):
            raise ValueError('Invalid pipe')
    else:
        if d['family'] != 'AF_UNIX' or not Path(address).is_absolute() or Path(address).name != 'handoff.sock':
            raise ValueError('Invalid socket')
        parent = Path(address).parent
        info = parent.stat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('Insecure socket directory')
    return d


def read_ipc(conn, family, timeout):
    """Bound a whole POSIX multiprocessing byte frame, not just its first byte.

    Unix Connection uses a signed 32-bit network-order size prefix. Our protocol
    never permits the extended-size frame. Duplicate the fd so conn retains
    ownership. Windows named pipes have a different message-oriented transport;
    retain its original poll/recv path until native verification is available.
    """
    if family != 'AF_UNIX':
        if not conn.poll(timeout): raise TimeoutError('IPC timeout')
        return conn.recv_bytes(MAX_FRAME)
    deadline = time.monotonic() + timeout
    with socket.socket(fileno=os.dup(conn.fileno())) as sock:
        def exact(n):
            data = bytearray()
            while len(data) < n:
                remaining = deadline - time.monotonic()
                if remaining <= 0: raise TimeoutError('IPC timeout')
                sock.settimeout(remaining)
                chunk = sock.recv(n-len(data))
                if not chunk: raise EOFError('Incomplete frame')
                data.extend(chunk)
            return bytes(data)
        size = struct.unpack('!i',exact(4))[0]
        if not 0 < size <= MAX_FRAME: raise ValueError('Invalid IPC frame size')
        return exact(size)


# Only public quality metadata may leave the desktop. Never forward an
# extractor dictionary, title, media URL or third-party error to the page.
VIDEO_CODES = ('sign_in','protected','private','gone','live','network','refused',
               'missing','no_formats','busy','disabled','unavailable','invalid_request')


def video_reply(result):
    if type(result) is not dict:
        return response('unavailable')
    code = result.get('code')
    if code in VIDEO_CODES:
        return response(code)
    rows = result.get('variants')
    if code != 'formats' or type(rows) is not list or not 1 <= len(rows) <= 8:
        return response('unavailable')
    clean = []
    previous = 2161
    for row in rows:
        if type(row) is not dict:
            return response('unavailable')
        h, size = row.get('height'), row.get('size')
        if type(h) is not int or not 0 < h < previous or (
                size is not None and (type(size) is not int or not 0 < size < 2**53)):
            return response('unavailable')
        clean.append({'height': h, 'size': size})
        previous = h
    return {'ok':True, 'code':'formats', 'variants':clean}


def lookup_video(key):
    from . import video
    try:
        info = video.inspect_video(key)
        # One best match per selectable ceiling, including non-standard heights.
        rows = []
        for limit in reversed(video.HEIGHTS):
            variant = next((v for v in info.variants if v.height <= limit), None)
            if variant and (not rows or rows[-1]['height'] != variant.height):
                rows.append({'height':variant.height, 'size':variant.size})
        return video_reply({'code':'formats','variants':rows}) if rows else response('no_formats')
    except DownloadError as exc:
        return response({video.SIGN_IN:'sign_in',video.PROTECTED:'protected',
                         video.PRIVATE:'private',video.GONE:'gone',video.LIVE:'live',
                         video.NETWORK:'network',video.REFUSED:'refused',video.MISSING:'missing'
                        }.get(str(exc),'no_formats'))
    except Exception:
        return response('no_formats')


def forward(data_dir, message, *, browser_input=None):
    """Called by one-shot browser host. All errors map to secret-free codes."""
    try:
        message = request(message)
    except (ValueError, DownloadError, UnicodeError, TypeError):
        return response('invalid_request')
    try:
        d = _descriptor(data_dir)
        with Client(d['address'], family=d['family']) as conn:
            conn.send_bytes(encode({'token': d['token'], 'request': message}))
            timeout = {'capture':100, 'video_info':45}.get(message['action'], 2)
            if browser_input is not None and message['action'] == 'capture':
                # One request per port. EOF or extra input invalidates the offer.
                # Closing this IPC connection also dismisses the desktop prompt.
                ready = wait([conn, browser_input], timeout)
                if browser_input in ready:
                    return None  # The port has gone away. There is no reply channel.
                if conn not in ready:
                    return response('declined')
                timeout = 2
            result = decode(read_ipc(conn, d['family'], timeout))
            if message['action'] == 'video_info':
                return video_reply(result)
            if type(result) is not dict or result.get('code') not in ('accepted', 'declined', 'ready', 'queued', 'busy', 'disabled', 'invalid_request', 'unauthorized'):
                return response('unavailable')
            return response(result['code'])
    except (OSError, EOFError, ValueError, TypeError, KeyError, UnicodeError):
        return response('unavailable')


class Capture:
    """One pending browser download. Only a successful add commits the handoff."""
    def __init__(self, url, name, stop):
        self.url, self.name, self.stop = url, name, stop
        self.deadline = time.monotonic() + 90
        self.lock = threading.RLock()
        self.done = threading.Event()
        self.accepted = False

    def pending(self):
        return not self.done.is_set() and not self.stop.is_set() and time.monotonic() < self.deadline

    def decline(self):
        with self.lock:
            self.done.set()

    def commit(self, add):
        with self.lock:
            if not self.pending():
                return None
            key = add()
            self.accepted = True
            self.done.set()
            return key


@dataclass(frozen=True)
class VideoLookup:
    key: str


class BrowserBridge:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.inbox = queue.Queue(MAX_PENDING)
        self.slots = threading.BoundedSemaphore(MAX_PENDING)
        self.lookups = threading.BoundedSemaphore(2)
        self.stop = threading.Event()
        self.token = secrets.token_hex(32)
        self.temp = None
        self.listener = None
        self.thread = None
        self.session = self.data_dir / SESSION
        self.closed = False
        if os.name == 'nt':
            self.family = 'AF_PIPE'
            self.address = r'\\.\pipe\VietFetch-' + secrets.token_hex(16)
        else:
            self.family = 'AF_UNIX'
            # Keep sockaddr_un short even on macOS with long user data paths.
            self.temp = Path(tempfile.mkdtemp(prefix='vietfetch-', dir='/tmp'))
            self.address = str(self.temp / 'handoff.sock')
        try:
            self.listener = Listener(self.address, family=self.family, backlog=8)
            _private_json(self.session, {'v': 1, 'family': self.family, 'address': self.address, 'token': self.token})
            self.thread = threading.Thread(target=self._serve, name='VietFetchHandoff', daemon=True)
            self.thread.start()
        except BaseException:
            self.close()
            raise

    def _serve(self):
        while not self.stop.is_set():
            try:
                conn = self.listener.accept()
            except (OSError, EOFError):
                break
            delegated = False
            try:
                if self.stop.is_set():
                    break
                value = decode(read_ipc(conn,self.family,1))
                result = self._handle(value)
                if isinstance(result, VideoLookup):
                    if not self.lookups.acquire(blocking=False):
                        conn.send_bytes(encode(response('busy')))
                    else:
                        try:
                            threading.Thread(target=self._lookup, args=(conn,result.key), daemon=True).start()
                            delegated = True
                        except RuntimeError:
                            self.lookups.release()
                            conn.send_bytes(encode(response('busy')))
                elif isinstance(result, Capture):
                    thread = threading.Thread(target=self._wait_capture, args=(conn,result), daemon=True)
                    thread.start()
                    delegated = True
                else:
                    conn.send_bytes(encode(result))
            except (TimeoutError, EOFError):
                continue
            except (OSError, ValueError, TypeError, UnicodeError):
                try:
                    conn.send_bytes(encode(response('invalid_request')))
                except (OSError, EOFError):
                    pass
            finally:
                if not delegated:
                    conn.close()

    def _lookup(self, conn, key):
        try:
            if not self.stop.is_set():
                result = lookup_video(key)
                if not self.stop.is_set():
                    conn.send_bytes(encode(result))
        except (OSError, EOFError, ValueError):
            pass
        finally:
            conn.close()
            self.lookups.release()

    def _wait_capture(self, conn, item):
        try:
            while item.pending() and not item.done.wait(.15):
                if conn.poll(0):  # The one-message host disconnected.
                    break
            item.decline()
            conn.send_bytes(encode(response('accepted' if item.accepted else 'declined')))
        except (EOFError, OSError, ValueError):
            pass
        finally:
            item.decline()
            conn.close()
            self.slots.release()

    def _handle(self, value):
        if self.stop.is_set():
            return response('disabled')
        if (type(value) is not dict or set(value) != {'token', 'request'} or
            type(value['token']) is not str or not value['token'].isascii() or
            not hmac.compare_digest(value['token'], self.token)):
            return response('unauthorized')
        try:
            msg = request(value['request'])
        except (ValueError, DownloadError, UnicodeError, TypeError):
            return response('invalid_request')
        if msg['action'] == 'ping':
            return response('ready')
        if msg['action'] == 'video_info':
            return VideoLookup(msg['id'])
        if msg['action'] == 'capture':
            if not self.slots.acquire(blocking=False):
                return response('busy')
            item = Capture(msg['url'], msg['name'], self.stop)
            try:
                self.inbox.put_nowait(item)
                return item
            except queue.Full:
                self.slots.release()
                return response('busy')
        try:
            if 'height' in msg:
                self.inbox.put_nowait(VideoOffer(msg['url'],msg['height']))
            else:
                self.inbox.put_nowait(msg['urls'] if msg['action']=='offer_many' else msg['url'])
        except queue.Full:
            return response('busy')
        return response('queued')

    def take(self):
        if self.stop.is_set():
            return None
        try:
            while True:
                item = self.inbox.get_nowait()
                if not isinstance(item, Capture) or item.pending():
                    return item
        except queue.Empty:
            return None

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.stop.set()
        try:
            # Do not remove a descriptor that belongs to a different session.
            if _descriptor(self.data_dir)['token'] == self.token:
                self.session.unlink(missing_ok=True)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if self.listener is not None:
            try:
                # Wake an accept() on the local listener. Never wait on the UI thread.
                def wake():
                    try:
                        with Client(self.address, family=self.family):
                            pass
                    except (OSError, EOFError):
                        pass
                threading.Thread(target=wake, daemon=True).start()
                if self.thread is not None:
                    self.thread.join(timeout=1.25)
                self.listener.close()
            except OSError:
                pass
        if self.temp is not None:
            shutil.rmtree(self.temp, ignore_errors=True)
        while self.take_raw() is not None:
            pass

    def take_raw(self):
        try:
            return self.inbox.get_nowait()
        except queue.Empty:
            return None
