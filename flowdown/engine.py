"""Local-first HTTP(S) download engine. Standard library only."""
from __future__ import annotations
import concurrent.futures as cf
from collections import deque
from .activity import Traffic
from . import video
import errno
import stat
from email.utils import parsedate_to_datetime
import math
import ssl
from contextlib import ExitStack
import hashlib
import http.client
import json
import os
import re
import shutil
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from . import __version__
from .vault import SourceVault
from .schedule import validate_window, next_window

CHUNK = 128 * 1024
TIMEOUT = 15
ACTIVE = ('queued', 'probing', 'downloading', 'pausing', 'verifying')

class DownloadError(Exception): pass
class NeedsLink(DownloadError): pass
class RangeUnsatisfiable(DownloadError): pass
class RangeRefused(DownloadError): pass
class Paused(Exception): pass
class SegmentAborted(DownloadError): pass
class TransientError(DownloadError):
    def __init__(self, message, status=None, retry_after=0):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def retry_after_seconds(value, now=None):
    """RFC Retry-After delta seconds or HTTP-date. Never expose raw headers."""
    if not value: return 0
    value = value.strip()
    try:
        if re.fullmatch(r'[0-9]+', value):
            return float(value) if len(value) < 16 else math.inf
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None: return 0
        return max(0, dt.timestamp() - (time.time() if now is None else now))
    except (ValueError, TypeError, OverflowError, OSError): return 0


def read_http(response, size):
    try: return response.read(size)
    except ssl.SSLError as e:
        if not isinstance(e, ssl.SSLEOFError):
            raise DownloadError('TLS connection failed; check certificate and link.') from None
        raise TransientError('TLS connection interrupted.') from None
    except (OSError, http.client.HTTPException):
        raise TransientError('Network interrupted during transfer.') from None


def validate_url(url: str) -> str:
    url = url.strip()
    try:
        p = urllib.parse.urlsplit(url)
        _ = p.port
    except ValueError:
        raise DownloadError('Invalid URL.') from None
    if p.scheme.lower() not in ('http', 'https') or not p.hostname or p.username is not None or p.password is not None or any(ord(c) < 32 or c.isspace() for c in url):
        raise DownloadError('Use a valid HTTP(S) URL without embedded credentials.')
    # Encode IRI components once. Preserve escaped bytes and order in signed links.
    try:
        host = p.netloc.encode('idna').decode('ascii') if not p.netloc.isascii() else p.netloc
        safe = "/[]%:@!$&'()*+,;=-._~"
        return urllib.parse.urlunsplit(p._replace(netloc=host,fragment='',
            path=urllib.parse.quote(p.path,safe=safe),
            query=urllib.parse.quote(p.query,safe=safe+'?[]')))
    except UnicodeError:
        raise DownloadError('Invalid URL.') from None


def suggested_name(url: str) -> str:
    key = video.video_id(url)
    if key:
        return 'YouTube-'+key+'.mp4'
    name = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit('/', 1)[-1])
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .') or 'download'
    if name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}:
        name = '_' + name
    return name[:160]


def public_url(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    # Any URL may contain a token in its path. Do not persist full URLs.
    return f'{p.scheme}://{p.netloc}/...'


def valid_hash(value: str | None) -> str | None:
    if not value: return None
    value = value.strip().lower()
    if not re.fullmatch(r'[0-9a-f]{64}', value):
        raise DownloadError('SHA-256 must contain 64 hexadecimal characters.')
    return value


def strong_etag(headers):
    v = headers.get('ETag', '').strip()
    return v if len(v) >= 2 and v.startswith('"') and v.endswith('"') else None


def content_length(headers):
    v = headers.get('Content-Length')
    if v is None: return None
    if not re.fullmatch(r'[0-9]+', v): raise DownloadError('Invalid Content-Length.')
    return int(v)


def parse_range(headers):
    m = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', headers.get('Content-Range', ''))
    if not m: raise DownloadError('Missing or invalid Content-Range.')
    start, end, total = map(int, m.groups())
    if not (0 <= start <= end < total): raise DownloadError('Invalid byte range.')
    return start, end, total


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        newurl = validate_url(newurl)
        if urllib.parse.urlsplit(req.full_url).scheme == 'https' and urllib.parse.urlsplit(newurl).scheme != 'https':
            raise DownloadError('HTTPS downgrade blocked.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_opener():
    # Frozen Python may not find its build machine's OpenSSL CA directory.
    context = ssl.create_default_context()
    try:
        import certifi
    except ImportError:
        pass  # Source runs can use the OS trust store alone.
    else:
        context.load_verify_locations(cafile=certifi.where())
    return urllib.request.build_opener(SafeRedirect(), urllib.request.HTTPSHandler(context=context))


OPENER = http_opener()


def open_http(url, headers=None):
    h = {'Accept-Encoding': 'identity', 'User-Agent': f'VietFetch/{__version__}'}
    h.update(headers or {})
    try:
        r = OPENER.open(urllib.request.Request(url, headers=h), timeout=TIMEOUT)
    except urllib.error.HTTPError as e:
        status = e.code
        delay = retry_after_seconds(e.headers.get('Retry-After'))
        e.close()
        if status in (400,405,501) and h.get('Range')=='bytes=0-0':
            raise RangeRefused(f'HTTP {status}: range probe refused.') from None
        if status == 416: raise RangeUnsatisfiable("HTTP 416: range unavailable.") from None
        if status in (401, 403, 410): raise NeedsLink(f'HTTP {status}: renewed access or link required.') from None
        if status in (408, 429, 500, 502, 503, 504): raise TransientError(f'HTTP {status}: temporary server error.', status, delay) from None
        raise DownloadError(f'HTTP {status}: request failed.') from None
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLError): raise DownloadError('TLS validation failed; check certificate and link.') from None
        raise TransientError('Network connection failed.') from None
    except ssl.SSLError:
        raise DownloadError('TLS connection failed; check certificate and link.') from None
    except (OSError, http.client.HTTPException):
        raise TransientError('Network connection failed.') from None
    except ValueError:
        raise DownloadError('Invalid HTTP request.') from None
    if r.headers.get('Content-Encoding', 'identity').lower() != 'identity':
        r.close(); raise DownloadError('Unexpected content encoding; download stopped safely.')
    return r


def source_key(url):
    # Keep query order and case, which can be meaningful for signed URLs.
    url=validate_url(url)
    key=video.video_id(url)
    if key:
        return resource_key('https://www.youtube.com/watch?v='+key)
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname.lower()
    if ':' in host:
        host = '[' + host + ']'
    if parts.port is not None and parts.port != (443 if parts.scheme == 'https' else 80):
        host += ':' + str(parts.port)
    return resource_key(parts._replace(netloc=host, path=parts.path or '/').geturl())


def resource_key(url):
    return hashlib.sha256(url.encode('utf-8')).hexdigest()

@dataclass(frozen=True)
class Probe:
    total: int | None
    etag: str | None
    ranged: bool
    identity: str


def probe(url, stream=None):
    try:
        r = open_http(url, {'Range': 'bytes=0-0'})
    except (RangeUnsatisfiable, RangeRefused):
        r = open_http(url)
    with ExitStack() as probe_scope:
        # Reuse the first full response, including redirects and one-use links.
        if r.status==200 and stream is not None:
            stream.append(r)
        else:
            probe_scope.enter_context(r)
        tag = strong_etag(r.headers)
        identity = resource_key(r.geturl())
        if r.status == 206:
            a, b, total = parse_range(r.headers)
            if (a, b) != (0, 0) or content_length(r.headers) not in (None, 1):
                raise DownloadError('Invalid probe response.')
            if len(read_http(r,2)) != 1: raise TransientError('Incomplete probe response.')
            return Probe(total, tag, bool(tag), identity)
        if r.status == 200:
            return Probe(content_length(r.headers), tag, False, identity)
        raise DownloadError('Unexpected response to probe.')


def checkpoint(part, out, n, digest):
    out.flush(); os.fsync(out.fileno())
    meta = part.with_suffix('.json'); tmp = part.with_suffix('.json.tmp')
    if meta.is_symlink() or tmp.is_symlink(): raise DownloadError('Unsafe checkpoint path.')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump({'bytes':n,'sha256':digest.hexdigest()}, f)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp,meta)


def restore_part(part, max_size):
    meta = part.with_suffix('.json')
    if part.is_symlink() or meta.is_symlink(): raise DownloadError('Unsafe partial file.')
    digest = hashlib.sha256()
    if not meta.exists():
        if part.exists():
            with part.open('wb'): pass
        return 0,digest
    try:
        record = json.loads(meta.read_text(encoding='utf-8')); n = record['bytes']; expected = record['sha256']
        if type(n) is not int or not 0 <= n <= max_size or not part.exists() or part.stat().st_size < n:
            raise ValueError()
        with part.open('r+b') as f:
            remaining = n
            while remaining:
                data = f.read(min(CHUNK,remaining))
                if not data: raise ValueError()
                digest.update(data); remaining -= len(data)
            if digest.hexdigest() != expected: raise ValueError()
            f.truncate(n)
        return n,digest
    except (ValueError, KeyError, TypeError, OSError):
        raise DownloadError('Local checkpoint is damaged; partials retained for inspection.') from None


def file_digest(path):
    sha = hashlib.sha256()
    size = 0
    with path.open('rb') as inp:
        while buf := inp.read(CHUNK):
            sha.update(buf)
            size += len(buf)
    return size, sha.hexdigest()


def require_space(folder, needed):
    if shutil.disk_usage(folder).free < needed:
        raise DownloadError('Insufficient disk space for download and verified final file; partials retained.')


def disk_error(exc):
    if exc.errno in (errno.ENOSPC, getattr(errno, 'EDQUOT', -1)):
        return 'Insufficient disk space or storage quota; partial data retained.'
    if exc.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
        return 'Destination or storage is not writable; partial data retained.'
    return 'I/O failure or interrupted transfer; partial data retained.'


def split_ranges(total: int, count: int):
    n = min(total, count)
    if not n: return []
    return [(total*i//n, total*(i+1)//n-1) for i in range(n)]


def planned_ranges(total, connections, balance=False):
    # Let faster workers claim a second block without adding connections.
    # Keep small files cheap and never repartition an existing checkpoint.
    blocks = min(connections, max(1, total // (48 * 1024)))
    if balance and connections > 1 and total >= connections * 4 * 1024 * 1024:
        blocks *= 2
    return split_ranges(total, blocks)


class Limiter:
    """Shared payload pacing, cancellable and dynamically configurable.

    A bounded token bucket permits at most one CHUNK of idle credit. Payload
    is charged after socket read and before disk write; this is not a wire cap.
    """
    def __init__(self, rate):
        self.rate = rate
        self.tokens = 0.0
        self.last = time.monotonic()
        self.lock = threading.Lock()
    def set_rate(self, rate):
        with self.lock:
            if rate != self.rate:
                self.rate = rate; self.tokens = 0.0; self.last = time.monotonic()
    def wait(self, size, stop, abort=None):
        while True:
            if stop.is_set(): raise Paused()
            if abort is not None and abort.is_set(): raise SegmentAborted('Other segment failed.')
            with self.lock:
                if not self.rate: return
                now = time.monotonic()
                self.tokens = min(max(CHUNK,size), self.tokens + max(0,now-self.last)*self.rate)
                self.last = now
                if self.tokens >= size:
                    self.tokens -= size
                    return
                delay = (size-self.tokens)/self.rate
            if stop.wait(min(.05, delay)): raise Paused()


class Engine:
    def __init__(self, data_dir: Path, max_active=3):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        # Single manager per database. OS releases the lock after process termination.
        self._lockfile = (self.data_dir/'manager.lock').open('a+b')
        try:
            if os.name == 'nt':
                import msvcrt
                self._lockfile.seek(0); self._lockfile.write(b'0'); self._lockfile.flush(); self._lockfile.seek(0)
                msvcrt.locking(self._lockfile.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self._lockfile.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self._lockfile.close(); raise DownloadError('Another VietFetch/FlowDown instance is using this library.') from None
        self.db = sqlite3.connect(self.data_dir/'library.sqlite3', check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('''CREATE TABLE IF NOT EXISTS downloads(
          id TEXT PRIMARY KEY, name TEXT NOT NULL, origin TEXT NOT NULL,
          target TEXT UNIQUE NOT NULL, state TEXT NOT NULL, total INTEGER,
          downloaded INTEGER NOT NULL DEFAULT 0, etag TEXT, mode TEXT,
          ranges TEXT, connections INTEGER NOT NULL, expected_hash TEXT,
          actual_hash TEXT, resource_key TEXT, error TEXT, speed_limit INTEGER NOT NULL DEFAULT 0,
          created REAL NOT NULL, updated REAL NOT NULL)''')
        # Additive migration; leave all existing download IDs and checkpoints intact.
        columns = {r[1] for r in self.db.execute('PRAGMA table_info(downloads)')}
        for col, spec in (('video_height','INTEGER NOT NULL DEFAULT 0'),('queue_rank','INTEGER'),('balance','INTEGER NOT NULL DEFAULT 0'),('source_digest','TEXT'),('restore_state','TEXT'), ('vault_digest','TEXT'), ('repeat_days','INTEGER NOT NULL DEFAULT 0'), ('repeat_name','TEXT'), ('scheduled_at','REAL'), ('stop_at','REAL'), ('retry_at','REAL'), ('retry_count','INTEGER NOT NULL DEFAULT 0'), ('priority','INTEGER NOT NULL DEFAULT 0'), ('queue_name',"TEXT NOT NULL DEFAULT ''"), ('publish_hash','TEXT'), ('publish_size','INTEGER'), ('saved_source','INTEGER NOT NULL DEFAULT 0')):
            if col not in columns: self.db.execute(f'ALTER TABLE downloads ADD COLUMN {col} {spec}')
        self.db.execute('CREATE INDEX IF NOT EXISTS source_index ON downloads(source_digest)')
        self.db.execute('CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value INTEGER NOT NULL)')
        self.db.execute("INSERT OR IGNORE INTO settings VALUES ('global_limit', 0), ('max_retries', 2)")
        self.traffic = Traffic(self.db)
        self.finished = deque(maxlen=100)
        self._recover_publications()
        self.restore_candidates = {
            r['id']: (r['restore_state'] or r['state'], r['retry_at'])
            for r in self.db.execute("SELECT * FROM downloads WHERE saved_source=1 AND vault_digest IS NOT NULL AND state!='completed'")
            if (r['restore_state'] or r['state']) in ('queued','scheduled','probing','downloading','verifying','retry_wait')
        }
        self.db.execute("UPDATE downloads SET restore_state=NULL WHERE restore_state IS NOT NULL")
        self.db.execute("UPDATE downloads SET state='needs_link', error='Re-enter the source URL to resume safely.', retry_at=NULL, retry_count=0 WHERE state IN ('queued','probing','downloading','pausing','verifying','paused','error','needs_link','scheduled','retry_wait')")
        self.db.commit()
        self.urls = {}  # Private URLs are never written to this database.
        self.vault = SourceVault()
        self.workers = {}
        self.stops = {}
        self.progress = {}
        self.task_limiters = {}
        self.max_active = max(1, min(int(max_active), 3))
        settings = dict(self.db.execute('SELECT key,value FROM settings'))
        self.global_limiter = Limiter(settings['global_limit'])
        self.max_retries = settings['max_retries']
        self.retry_deadlines = {}
        self.host_cooldown = {}
        self.closed = False
        self._scheduler_stop = threading.Event()
        self._scheduler = threading.Thread(target=self._schedule_loop, name='flowdown-scheduler', daemon=True)
        self._scheduler.start()

    def _recover_publications(self):
        """Recover only a proven publication; never create or replace a file here.

        A durable digest/size is recorded before os.link. A target must still
        be the very same regular file as the stage AND match the digest. A
        collision or uncertain identity remains for explicit user review.
        """
        rows = list(self.db.execute("SELECT * FROM downloads WHERE state != 'completed' AND publish_hash IS NOT NULL AND publish_size IS NOT NULL"))
        for r in rows:
            row = dict(r)
            target = Path(row['target'])
            work = self._workdir(row)
            stage = work/'final.tmp'
            try:
                if work.is_symlink() or stage.is_symlink() or target.is_symlink():
                    continue
                if not stat.S_ISREG(stage.stat().st_mode) or not stat.S_ISREG(target.stat().st_mode):
                    continue
                if not os.path.samefile(stage, target) or target.stat().st_size != row['publish_size']:
                    continue
                size, digest = file_digest(target)
                if (size, digest) != (row['publish_size'], row['publish_hash']):
                    continue
                if row['expected_hash'] and digest != row['expected_hash']:
                    continue
            except (OSError, ValueError):
                continue
            self._set(row['id'], state='completed', downloaded=size, total=size,
                      actual_hash=digest, error=None, scheduled_at=None,
                      stop_at=None, retry_at=None, publish_hash=None, publish_size=None)
            # Commit before cleanup. If cleanup fails, leave data intact.
            try: shutil.rmtree(work)
            except OSError: pass

    def _get(self, id):
        with self.lock:
            r = self.db.execute('SELECT * FROM downloads WHERE id=?', (id,)).fetchone()
            if not r: raise DownloadError('Download not found.')
            return dict(r)

    def _set(self, id, **fields):
        with self.lock:
            if 'scheduled_at' in fields and fields['scheduled_at'] is None:
                fields.update(repeat_days=0, repeat_name=None)
            fields['updated'] = time.time()
            sql = ','.join(f'{k}=?' for k in fields)
            self.db.execute(f'UPDATE downloads SET {sql} WHERE id=?', (*fields.values(), id))
            self.db.commit()

    def list(self):
        with self.lock:
            rows = [dict(r) for r in self.db.execute('SELECT *,rowid AS insertion_order FROM downloads ORDER BY created DESC, rowid DESC')]
            for r in rows:
                if r['id'] in self.progress: r.update(self.progress[r['id']])
            return rows

    def traffic_report(self, period, day):
        with self.lock:
            return self.traffic.report(period, day)

    def completed_events(self):
        with self.lock:
            result = list(self.finished)
            self.finished.clear()
            return result

    def move_queued(self, source, target):
        """Move to the target slot, never reclassifying priority or resuming jobs."""
        with self.lock:
            if self.closed:
                return False
            rows = self.db.execute("""SELECT id, priority FROM downloads WHERE state='queued'
                ORDER BY priority DESC, queue_rank IS NULL, queue_rank, created, rowid""")
            priorities = dict(rows)
            if source not in priorities or priorities[source]!=priorities.get(target):
                return False
            ids = [k for k,v in priorities.items() if v==priorities[source]]
            index = ids.index(target)
            ids.remove(source)
            ids.insert(index,source)
            with self.db:
                self.db.executemany('UPDATE downloads SET queue_rank=? WHERE id=?',enumerate(ids))
            return True

    def settings(self):
        with self.lock: return {'global_limit': self.global_limiter.rate, 'max_retries': self.max_retries}

    def configure(self, global_limit, max_retries):
        if type(global_limit) is not int or not 0 <= global_limit <= 2**40: raise DownloadError('Global limit must be a non-negative integer (bytes/s).')
        if type(max_retries) is not int or not 0 <= max_retries <= 5: raise DownloadError('Retry count must be between 0 and 5.')
        with self.lock:
            if self.closed: raise DownloadError('VietFetch is closing.')
            self.db.executemany('UPDATE settings SET value=? WHERE key=?', [(global_limit,'global_limit'), (max_retries,'max_retries')]); self.db.commit()
            self.global_limiter.set_rate(global_limit); self.max_retries = max_retries
            # Disabling or reducing retries cancels automatic attempts beyond the new budget.
            for row in list(self.db.execute("SELECT id,retry_count FROM downloads WHERE state IN ('retry_wait','queued')")):
                if row['retry_count'] > max_retries:
                    self.retry_deadlines.pop(row['id'],None)
                    self._set(row['id'],state='error',retry_at=None,error='Automatic retry disabled or retry budget reduced.')

    def appearance(self):
        with self.lock:
            values = dict(self.db.execute(
                "SELECT key,value FROM settings WHERE key IN ('ui_english','ui_dark')"))
        return ('en' if values.get('ui_english') == 1 else 'vi',
                'dark' if values.get('ui_dark') == 1 else 'light')

    def save_appearance(self, *, lang=None, theme=None):
        changes = []
        if lang is not None:
            if lang not in ('vi', 'en'):
                raise ValueError('Invalid language')
            changes.append(('ui_english', int(lang == 'en')))
        if theme is not None:
            if theme not in ('light', 'dark'):
                raise ValueError('Invalid theme')
            changes.append(('ui_dark', int(theme == 'dark')))
        try:
            with self.lock, self.db:
                self.db.executemany("INSERT OR REPLACE INTO settings VALUES (?, ?)", changes)
        except sqlite3.Error:
            raise DownloadError('Could not save appearance settings.') from None

    def automatic_update_check(self):
        with self.lock:
            row = self.db.execute("SELECT value FROM settings WHERE key='auto_check_updates'").fetchone()
            return row is not None and row['value'] == 1

    def set_automatic_update_check(self, enabled):
        try:
            with self.lock, self.db:
                self.db.execute("INSERT OR REPLACE INTO settings VALUES ('auto_check_updates', ?)", (int(enabled),))
        except sqlite3.Error:
            raise DownloadError('Could not save the update preference.') from None

    def set_queue(self, id, queue_name, priority):
        self.edit_queue([id], queue_name=queue_name, priority=priority)

    def edit_queue(self, ids, *, queue_name=None, priority=None, speed_limit=None):
        """Apply only supplied fields, with speed in bytes per second."""
        if queue_name is not None:
            queue_name = queue_name.strip()
            if len(queue_name) > 40 or any(ord(c)<32 for c in queue_name):
                raise DownloadError('Queue name must be 40 characters or fewer, without control characters.')
        if priority is not None and (type(priority) is not int or priority not in (-1,0,1)):
            raise DownloadError('Choose low, normal, or high priority.')
        if speed_limit is not None and (type(speed_limit) is not int or not 0 <= speed_limit <= 2**40):
            raise DownloadError('Speed limit must be between 0 and 1 TiB/s.')
        with self.lock:
            if self.closed: raise DownloadError('VietFetch is closing.')
            keys = tuple(dict.fromkeys(ids))
            for key in keys:
                self._get(key)
            now = time.time()
            with self.db:
                self.db.executemany("""UPDATE downloads SET queue_name=COALESCE(?,queue_name),
                    priority=COALESCE(?,priority), speed_limit=COALESCE(?,speed_limit),
                    updated=? WHERE id=?""",
                    [(queue_name, priority, speed_limit, now, key) for key in keys])
            if speed_limit is not None:
                for key in keys:
                    if key in self.task_limiters:
                        self.task_limiters[key].set_rate(speed_limit)
            if priority is not None or queue_name is not None:
                self._dispatch()

    def group_action(self, queue_name, action):
        """Act on a snapshot of an exact group, never the filtered UI subset.

        Pause cancels active one-time windows. Resume only idle paused rows with
        a known source and no pending schedule or destructive single-mode restart.
        Other states remain unchanged and are counted for review.
        """
        if type(queue_name) is not str or action not in ('pause', 'resume'):
            raise DownloadError('Select an exact group and a valid action.')
        return self._queue_action(queue_name, action)

    def all_action(self, action):
        if action not in ('pause', 'resume'):
            raise DownloadError('Select an exact group and a valid action.')
        return self._queue_action(None, action)

    def selected_action(self, ids, action):
        if action not in ('pause', 'resume'):
            raise DownloadError('Select an exact group and a valid action.')
        return self._queue_action(None, action, frozenset(ids))

    def _queue_action(self, queue_name, action, selected=None):
        with self.lock:
            if self.closed: raise DownloadError('VietFetch is closing.')
            query = 'SELECT * FROM downloads'
            params = ()
            if queue_name is not None:
                query += ' WHERE queue_name=?'
                params = (queue_name,)
            rows = list(self.db.execute(query + ' ORDER BY priority DESC, queue_rank IS NULL, queue_rank, created, rowid', params))
            if selected is not None:
                rows = [row for row in rows if row["id"] in selected]
            result = dict(total=len(rows), changed=0, skipped=0, needs_link=0, needs_review=0, schedules_cancelled=0)
            for row in rows:
                id, state = row['id'], row['state']
                if action == 'pause':
                    if state in ('queued','scheduled','retry_wait','probing','downloading'):
                        self.pause(id)
                        result['changed'] += 1
                        result['schedules_cancelled'] += int(row['scheduled_at'] is not None)
                    else:
                        result['skipped'] += 1
                else:
                    if state == 'needs_link' or (state == 'paused' and id not in self.urls):
                        result['needs_link'] += 1
                    elif state == 'error' or (state == 'paused' and (row['scheduled_at'] is not None or (row['mode'] == 'single' and row['downloaded']))):
                        result['needs_review'] += 1
                    elif state == 'paused' and id not in self.workers:
                        self.retry_deadlines.pop(id,None)
                        self._set(id,state='queued',error=None,origin=public_url(self.urls[id]),source_digest=source_key(self.urls[id]),scheduled_at=None,stop_at=None,retry_at=None,retry_count=0)
                        result['changed'] += 1
                    else:
                        result['skipped'] += 1
            # All candidates are queued before dispatch so normal priority applies.
            if action == 'resume': self._dispatch()
            return result

    def folder_rules(self):
        with self.lock:
            row = self.db.execute("SELECT value FROM preferences WHERE key='folders'").fetchone()
            return json.loads(row[0]) if row else []

    def save_folder_rules(self, rules):
        from .filing import normalize
        value = json.dumps([normalize(*rule) for rule in rules])
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES ('folders',?)", (value,))

    def duplicate(self, url):
        key = source_key(url)
        with self.lock:
            row = self.db.execute('''SELECT id,name,state FROM downloads
                WHERE source_digest=? OR (source_digest IS NULL AND
                    (resource_key=? OR vault_digest=?))
                ORDER BY state='needs_link' DESC, state='completed', created DESC LIMIT 1''',
                (key, resource_key(validate_url(url)), resource_key(validate_url(url)))).fetchone()
            return dict(row) if row else None

    def add(self, url, target, connections=4, expected_hash=None, speed_limit=0, start=True, *, balance=False, video_height=0):
        url = validate_url(url)
        if video_height and (video_height not in video.HEIGHTS or not video.video_id(url)):
            raise DownloadError('Invalid video height.')
        if not 1 <= int(connections) <= 16: raise DownloadError('Connections must be between 1 and 16.')
        if not 0 <= int(speed_limit) <= 2**40: raise DownloadError('Speed limit must be between 0 and 1 TiB/s.')
        target = Path(target).expanduser().absolute()
        if not target.name or target.name in ('.','..') or not target.parent.is_dir():
            raise DownloadError('Choose an existing destination folder and file name.')
        if target.name != suggested_name('https://local/' + urllib.parse.quote(target.name, safe='')):
            raise DownloadError('Choose a safe, cross-platform filename (maximum 160 characters).')
        target = target.parent.resolve() / target.name
        if os.path.lexists(target): raise DownloadError('Destination already exists; choose another filename.')
        expected_hash = valid_hash(expected_hash)
        id = uuid.uuid4().hex; now = time.time()
        with self.lock:
            if self.closed: raise DownloadError('VietFetch is closing.')
            try:
                self.db.execute('INSERT INTO downloads(id,name,origin,target,state,connections,expected_hash,speed_limit,created,updated,source_digest,balance,video_height) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)', (id,target.name,public_url(url),str(target),'queued' if start else 'paused',int(connections),expected_hash,int(speed_limit),now,now,source_key(url),int(balance),video_height))
                self.db.commit()
            except sqlite3.IntegrityError:
                self.db.rollback(); raise DownloadError('Destination reserved by another download.') from None
            self.urls[id] = url
            self._dispatch()
        return id

    def video_key(self, id):
        """Return only a public video ID from the current in-memory source."""
        with self.lock:
            url = self.urls.get(id)
            return video.video_id(url) if url else None

    def has_source(self, id):
        with self.lock: return id in self.urls

    def schedule(self, id, start, end=None, new_url=None, *, repeat_days=0):
        self.schedule_many([id], start, end, new_url=new_url, repeat_days=repeat_days)

    def schedule_many(self, ids, start, end=None, *, gap_minutes=0, new_url=None, repeat_days=0):
        """One common deadline, staggered earliest starts in the supplied order."""
        keys = tuple(dict.fromkeys(ids))
        if type(repeat_days) is not int or repeat_days not in (0,1,7):
            raise ValueError('Choose daily or weekly recurrence.')
        if repeat_days and end is not None and end - start > repeat_days * 86400:
            raise ValueError('The stop time must not overlap the next occurrence.')
        if type(gap_minutes) is not int or not 0 <= gap_minutes <= 1440:
            raise ValueError('Choose an interval from 0 to 1440 minutes.')
        if new_url is not None and len(keys) != 1:
            raise DownloadError('Re-enter the source URL before scheduling.')
        with self.lock:
            if self.closed: raise DownloadError('VietFetch is closing.')
            now = time.time()
            updates = []
            for index, key in enumerate(keys):
                row = self._get(key)
                if key in self.workers or row['state'] not in ('paused','queued','scheduled','error','needs_link','retry_wait'):
                    raise DownloadError('Pause an unfinished task before scheduling it.')
                when = start + index * gap_minutes * 60
                validate_window(when, end, now)
                url = validate_url(new_url) if new_url is not None else self.urls.get(key)
                if not url: raise DownloadError('Re-enter the source URL before scheduling.')
                if new_url is not None:
                    from .relink import check_replacement
                    check_replacement(row, url)
                updates.append((when, end, public_url(url), source_key(url), now, repeat_days,
                                (row['repeat_name'] or row['name']) if repeat_days else None, key))
            with self.db:
                self.db.executemany("""UPDATE downloads SET state='scheduled',scheduled_at=?,
                    stop_at=?,origin=?,source_digest=?,updated=?,repeat_days=?,repeat_name=?,error=NULL,retry_count=0,retry_at=NULL WHERE id=?""", updates)
            if new_url is not None:
                if row['vault_digest'] and row['vault_digest'] != hashlib.sha256(url.encode()).hexdigest():
                    self._set(keys[0], vault_digest=None)
                self.urls[keys[0]] = url
            for key in keys:
                self.retry_deadlines.pop(key, None)

    def cancel_schedule(self, id):
        self.cancel_schedules([id])

    def cancel_schedules(self, ids):
        with self.lock:
            if self.closed: raise DownloadError('VietFetch is closing.')
            updates = []
            for key in dict.fromkeys(ids):
                row = self._get(key)
                state = row['state']
                if key in self.workers or state not in ('scheduled','queued','paused','needs_link','error','retry_wait') or row['scheduled_at'] is None:
                    raise DownloadError('No idle schedule to cancel.')
                updates.append(('paused' if state in ('scheduled','queued','retry_wait') else state, time.time(), key))
            with self.db:
                self.db.executemany("""UPDATE downloads SET state=?,updated=?,scheduled_at=NULL,
                    stop_at=NULL,repeat_days=0,repeat_name=NULL,retry_at=NULL,retry_count=0 WHERE id=?""", updates)
            for _, _, key in updates:
                self.retry_deadlines.pop(key, None)

    def _expire_window(self, key, now):
        with self.lock:
            row = self._get(key)
            self.retry_deadlines.pop(key, None)
            if self.closed and (row['repeat_days'] or row['restore_state']):
                self._set(key, state='needs_link', retry_at=None, error='Re-enter URL and confirm a new schedule.')
            elif row['repeat_days'] and row['stop_at'] is not None and now >= row['stop_at']:
                start, end = next_window(row['scheduled_at'], row['stop_at'], row['repeat_days'], now)
                self._set(key, state='scheduled', scheduled_at=start, stop_at=end,
                          retry_at=None, retry_count=0, error=None)
            else:
                self._set(key, state='paused', scheduled_at=None, stop_at=None, retry_at=None,
                          error='Scheduled window ended before transfer started.' if row['state'] in ('queued','scheduled','retry_wait') else None)

    def _repeat_completed(self, row, url):
        # Called under the engine lock after successful verification and publication.
        now = time.time()
        start, end = next_window(row['scheduled_at'], row['stop_at'], row['repeat_days'], now)
        original = Path(row['repeat_name'] or row['name'])
        parent = Path(row['target']).parent
        stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(start))
        suffix = original.suffix[:40]
        stem = original.stem[:100]
        key = uuid.uuid4().hex
        for i in range(1000):
            name = f"{stem}-{stamp}{'-'+str(i) if i else ''}{suffix}"
            target = parent / name
            if not os.path.lexists(target) and not self.db.execute(
                    'SELECT 1 FROM downloads WHERE target=?', (str(target),)).fetchone():
                break
        else:
            raise DownloadError('Destination reserved by another download.')
        with self.db:
            self.db.execute("""INSERT INTO downloads
                (id,name,origin,target,state,connections,expected_hash,speed_limit,created,updated,
                 priority,queue_name,scheduled_at,stop_at,repeat_days,repeat_name,source_digest,balance,video_height)
                VALUES(?,?,?,?,'scheduled',?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (key,name,public_url(url),str(target),row['connections'],row['expected_hash'],
                 row['speed_limit'],now,now,row['priority'],row['queue_name'],start,end,
                 row['repeat_days'],original.name,source_key(url),row['balance'],row['video_height']))
        self.urls[key] = url

    def _schedule_loop(self):
        while not self._scheduler_stop.wait(.2):
            with self.lock:
                if self.closed: return
                self._tick_schedule(time.time())
                self.traffic.flush()

    def _tick_schedule(self, now):
        # Called with engine lock; expire queued windows before dispatching anything.
        if self.closed: return
        rows = list(self.db.execute("SELECT * FROM downloads WHERE scheduled_at IS NOT NULL AND state IN ('scheduled','queued','probing','downloading','pausing','retry_wait')"))
        for row in rows:
            id = row['id']; st = row['state']; end = row['stop_at']
            if end is not None and now >= end:
                if st in ('scheduled','queued','retry_wait'):
                    self.retry_deadlines.pop(id,None)
                    self._expire_window(id, now)
                elif st in ('probing','downloading') and id in self.stops:
                    self._set(id,state='pausing',error=None)
                    self.stops[id].set()
            elif st == 'scheduled' and now >= row['scheduled_at']:
                if id not in self.urls:
                    self._set(id,state='needs_link',error='Re-enter URL and confirm a new schedule.')
                else:
                    self._set(id,state='queued',error=None)
        # Retry deadlines use monotonic time so wall-clock adjustments do not bypass backoff.
        monotonic_now = time.monotonic()
        for id,deadline in list(self.retry_deadlines.items()):
            if id not in self.workers and monotonic_now >= deadline:
                self.retry_deadlines.pop(id,None)
                if self._get(id)['state']=='retry_wait': self._set(id,state='queued',retry_at=None,error=None)
        self.host_cooldown = {k:v for k,v in self.host_cooldown.items() if v > monotonic_now}
        self._dispatch()

    def _dispatch(self):
        # Caller holds lock. Global cap; at most one active task per host.
        if self.closed: return
        used = {urllib.parse.urlsplit(self.urls[i]).hostname for i in self.workers if i in self.urls}
        rows = list(self.db.execute("SELECT id,scheduled_at,stop_at FROM downloads WHERE state='queued' ORDER BY priority DESC, queue_rank IS NULL, queue_rank, created, rowid"))
        for row in rows:
            if len(self.workers) >= self.max_active: break
            id = row['id']
            if id in self.workers: continue
            now = time.time()
            if row['scheduled_at'] is not None and now < row['scheduled_at']: continue
            if row['stop_at'] is not None and now >= row['stop_at']:
                self._expire_window(id, now); continue
            url = self.urls.get(id)
            if not url:
                self._set(id, state='needs_link', error='Enter the source URL.'); continue
            host = urllib.parse.urlsplit(url).hostname
            if host in used or self.host_cooldown.get(host,0)>time.monotonic(): continue
            used.add(host)
            event = threading.Event(); self.stops[id] = event
            self._set(id,state='probing',error=None)
            worker = threading.Thread(target=self._run, args=(id,url,event), name='flowdown-'+id[:8], daemon=False)
            self.workers[id] = worker; worker.start()

    def pause(self, id):
        with self.lock:
            row = self._get(id)
            if row['state'] in ('queued','scheduled','retry_wait'):
                self.retry_deadlines.pop(id,None)
                self._set(id,state='paused',scheduled_at=None,stop_at=None,error=None,retry_at=None,retry_count=0); return
            if id in self.workers and row['state'] != 'verifying':
                self._set(id,state='pausing',scheduled_at=None,stop_at=None); self.stops[id].set()
            elif row['state'] == 'verifying': raise DownloadError('Final verification is in progress.')

    def resume(self, id, new_url=None, *, checked_video=None):
        with self.lock:
            if self.closed: raise DownloadError('VietFetch is closing.')
            row = self._get(id)
            if id in self.workers or row['state'] == 'completed': raise DownloadError('Task cannot be resumed now.')
            height = row['video_height']
            if checked_video is not None:
                key, revision, height = checked_video
                if (new_url is not None or not key or self.video_key(id) != key or
                        row['updated'] != revision or row['state'] != 'error' or row['mode'] == 'ranged'):
                    raise DownloadError('The download changed. Check the video again.')
                if type(height) is not int or height not in (0, *video.HEIGHTS):
                    raise DownloadError('Invalid video height.')
                if os.path.lexists(row['target']):
                    raise DownloadError('Destination exists; no overwrite performed.')
            if new_url is not None:
                from .relink import check_replacement
                url = validate_url(new_url)
                check_replacement(row, url)
                if row['vault_digest'] and row['vault_digest'] != hashlib.sha256(url.encode()).hexdigest():
                    self._set(id, vault_digest=None)
                self.urls[id] = url
            if id not in self.urls:
                self._set(id,state='needs_link',error='Re-enter the source URL.'); return
            self.retry_deadlines.pop(id,None)
            self._set(id,state='queued',error=None,origin=public_url(self.urls[id]),source_digest=source_key(self.urls[id]),
                      scheduled_at=None,stop_at=None,retry_at=None,retry_count=0,video_height=height)
            self._dispatch()

    def browser_option(self,name,value=None):
        if name not in ('browser_wake','guide_rc4'):
            raise ValueError
        with self.lock, self.db:
            if value is not None:
                self.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(name,int(value)))
            entry=self.db.execute('SELECT value FROM settings WHERE key=?',(name,)).fetchone()
            return bool(entry and entry[0])

    def startup_options(self):
        with self.lock:
            values = dict(self.db.execute("SELECT key,value FROM settings WHERE key IN ('restore_queue','browser_start')"))
            return tuple(values.get(key, 0) == 1 for key in ('restore_queue','browser_start'))

    def save_startup_options(self, restore, browser):
        with self.lock, self.db:
            self.db.executemany("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",
                                [('restore_queue', int(restore)), ('browser_start', int(browser))])

    def restore_queue(self):
        """Consume the startup snapshot once, admitting saved sources before dispatch."""
        with self.lock:
            if self.closed or not self.startup_options()[0]:
                return 0, 0
            candidates, self.restore_candidates = self.restore_candidates, {}
            restored = 0
            for key, (previous, retry_at) in candidates.items():
                row = self._get(key)
                if (row['state'] != 'needs_link' or not row['saved_source'] or
                        (row['mode']=='single' and (row['downloaded'] or (self._workdir(row)/'single.part').exists()))
                        or os.path.lexists(row['target'])):
                    continue
                try:
                    url = self.vault.read(key)
                    if not url or hashlib.sha256(url.encode()).hexdigest() != row['vault_digest']:
                        continue
                    url = validate_url(url)
                except (ValueError, DownloadError, OSError):
                    continue
                now = time.time()
                start, end = row['scheduled_at'], row['stop_at']
                if end is not None and end <= now:
                    if not row['repeat_days'] or start is None:
                        continue
                    start, end = next_window(start, end, row['repeat_days'], now)
                state = 'scheduled' if start is not None and start > now else 'queued'
                if previous == 'retry_wait' and retry_at and retry_at > now and state == 'queued':
                    state = 'retry_wait'
                    self.retry_deadlines[key] = time.monotonic() + retry_at-now
                self.urls[key] = url
                self._set(key, state=state, scheduled_at=start, stop_at=end, error=None,
                          retry_at=retry_at if state=='retry_wait' else None)
                restored += 1
            self._dispatch()
            return restored, len(candidates)-restored

    def remember_source(self, id):
        with self.lock:
            if self.closed:
                raise DownloadError('VietFetch is closing.')
            row = self._get(id)
            url = self.urls.get(id)
            if not url:
                raise DownloadError('Re-enter the source before saving it.')
            # Persist cleanup metadata before writing the secret. After an
            # interruption, a missing vault item is handled like an expired link.
            if not row['saved_source']:
                self._set(id, saved_source=1)
            self._set(id, vault_digest=None)
            try:
                self.vault.save(id, url)
            except ValueError:
                if not row['saved_source']:
                    self._set(id, saved_source=0)
                raise
            self._set(id, vault_digest=hashlib.sha256(url.encode()).hexdigest())

    def forget_source(self, id):
        with self.lock:
            if self._get(id)['saved_source']:
                self.vault.delete(id)
                self._set(id, saved_source=0, vault_digest=None)

    def resume_from_vault(self, id):
        with self.lock:
            if self.closed:
                raise DownloadError('VietFetch is closing.')
            row = self._get(id)
            if not row['saved_source'] or id in self.workers or row['state'] == 'completed':
                raise DownloadError('No saved source is available for this download.')
            url = self.vault.read(id)
            if url is None:
                self._set(id, saved_source=0, vault_digest=None)
                raise DownloadError('The saved source is missing. Re-enter the download URL.')
            if not row['vault_digest'] or resource_key(url) != row['vault_digest']:
                raise DownloadError('The saved source is out of date. Save the current link again.')
            self.resume(id, url)

    def _workdir(self, row):
        return Path(row['target']).parent / ('.flowdown-' + row['id'])

    def remove(self, id):
        # Remove metadata and only FlowDown-owned partials. Never final file.
        with self.lock:
            if id in self.workers: raise DownloadError('Pause the task before removing it.')
            row = self._get(id)
            work = self._workdir(row)
            if work.is_symlink(): raise DownloadError('Unexpected partial directory; remove manually.')
            self.forget_source(id)
            if work.exists(): shutil.rmtree(work)
            self.db.execute('DELETE FROM downloads WHERE id=?',(id,)); self.db.commit()
            self.urls.pop(id,None); self.progress.pop(id,None); self.retry_deadlines.pop(id,None)

    def _update_progress(self, id, downloaded, total, started, initial, segments=(), worker_bytes=()):
        with self.lock:
            old = self.progress.get(id)
            previous = old['downloaded'] if old and old.get('started')==started else initial
            self.traffic.receive(downloaded-previous)
            elapsed = max(time.monotonic()-started, 0.1)
            self.progress[id] = {'started': started, 'worker_bytes': worker_bytes, 'segments': segments, 'downloaded': downloaded, 'total': total, 'speed': max(0,(downloaded-initial)/elapsed)}

    def _run(self, id, url, stop):
        row = self._get(id); work = self._workdir(row)
        try:
            self._download(id, row, url, stop, work)
        except Paused:
            self._expire_window(id, time.time())
        except TransientError as e:
            with self.lock:
                current = self._get(id)
                delay = max(2**current['retry_count'], e.retry_after)
                if e.status in (429,503) or e.retry_after:
                    host = urllib.parse.urlsplit(url).hostname
                    self.host_cooldown[host] = max(self.host_cooldown.get(host,0),time.monotonic()+delay)
                if stop.is_set() or self.closed or (current['stop_at'] is not None and time.time()+delay >= current['stop_at']):
                    if current['repeat_days'] and current['stop_at'] is not None and not self.closed:
                        self._expire_window(id, max(time.time(), current['stop_at']))
                    else:
                        self._set(id,state='paused',error='Retry cancelled or outside scheduled window.',scheduled_at=None,stop_at=None,retry_at=None)
                elif current['retry_count'] < self.max_retries and delay <= 300:
                    self.retry_deadlines[id] = time.monotonic()+delay
                    self._set(id,state='retry_wait',retry_count=current['retry_count']+1,retry_at=time.time()+delay,error=str(e))
                else:
                    self._set(id,state='error',retry_at=None,error=str(e)+' Retry budget exhausted or server requested a long delay.')
        except NeedsLink as e:
            self._expire_window(id, time.time()) if stop.is_set() else self._set(id,state='needs_link',error=str(e),retry_at=None)
        except DownloadError as e:
            self._expire_window(id, time.time()) if stop.is_set() else self._set(id,state='error',error=str(e),retry_at=None)
        except OSError as e:
            self._set(id,state='error',error=disk_error(e))
        except (http.client.HTTPException, sqlite3.Error):
            self._set(id,state='error',error='I/O failure or interrupted transfer; partial data retained.')
        except Exception:
            self._set(id,state='error',error='Unexpected engine error; partial data retained.')
        finally:
            with self.lock:
                self.task_limiters.pop(id, None)
                p = self.progress.pop(id,None)
                if p and self._get(id)['state'] != 'completed': self._set(id,downloaded=int(p['downloaded']))
                self.workers.pop(id,None); self.stops.pop(id,None)
                if self._get(id)['state'] == 'completed':
                    if row['repeat_days']:
                        try:
                            latest = self._get(id)
                            row.update(speed_limit=latest['speed_limit'], priority=latest['priority'],
                                       queue_name=latest['queue_name'])
                            self._repeat_completed(row, url)
                        except (OSError, ValueError, OverflowError, sqlite3.Error, DownloadError):
                            self._set(id, error='Could not create the next scheduled download.')
                    self.urls.pop(id,None)
                self._dispatch()

    def _download(self,id,row,url,stop,work):
        stream = []
        try:
            return self._transfer(id,row,url,stop,work,stream)
        finally:
            if stream:
                stream[0].close()

    def _transfer(self,id,row,url,stop,work,stream):
        target = Path(row['target'])
        if os.path.lexists(target): raise DownloadError('Destination exists; no overwrite performed.')
        if stop.is_set(): raise Paused()
        key = video.video_id(url)
        if key=='':
            raise DownloadError(video.INVALID)
        if key and row['mode']=='ranged':
            raise DownloadError('Remote identity changed or cannot be verified. Original partials preserved; use original link or create a new task.')
        info = Probe(None,None,False,resource_key(url)) if key else probe(url, stream)
        if stop.is_set(): raise Paused()
        if work.is_symlink(): raise DownloadError('Unsafe partial directory.')
        work.mkdir(exist_ok=True)
        mode = 'ranged' if info.ranged and info.total else 'single'
        if row['mode'] == 'ranged':
            if mode != 'ranged' or info.etag != row['etag'] or info.total != row['total'] or (info.identity != row['resource_key'] and not row['expected_hash']):
                raise DownloadError('Remote identity changed or cannot be verified. Original partials preserved; use original link or create a new task.')
            ranges = json.loads(row['ranges'])
        elif mode == 'ranged':
            ranges = planned_ranges(info.total, row['connections'], row['balance'])
        else: ranges = []
        if stop.is_set(): raise Paused()
        self._set(id,state='downloading',total=info.total,etag=info.etag,resource_key=info.identity,mode=mode,ranges=json.dumps(ranges),error=None,downloaded=0,publish_hash=None,publish_size=None)
        # The user may have changed the limit while the probe was in flight.
        with self.lock:
            limiter = self.task_limiters[id] = Limiter(self._get(id)['speed_limit'])
        started = time.monotonic(); counts = {}; hashes = {}; plock = threading.Lock()
        if key:
            last = 0
            def report(n,total):
                nonlocal last
                if n>last:
                    limiter.wait(n-last,stop)
                    self.global_limiter.wait(n-last,stop)
                    self._update_progress(id,n,total,started,0)
                    last=n
            part = video.download(key,work,report,stop,row["video_height"])
            size = part.stat().st_size
            if not last:
                report(size,size)
            info = Probe(size,None,False,info.identity)
            parts = [part]
        elif mode == 'ranged':
            for a,b in ranges:
                f = work/f'{a}-{b}.part'
                counts[a],hashes[a] = restore_part(f,b-a+1)
            initial = sum(counts.values())
            # Reserve for remaining segments and full merged file.
            require_space(target.parent, 2*info.total-initial)
            workers = {}
            def report_segments():
                # Called before workers start, or while holding plock.
                snapshot = tuple((counts[a], b-a+1) for a,b in ranges)
                self._update_progress(id, sum(counts.values()), info.total, started, initial, snapshot, tuple(workers.values()))

            report_segments()
            abort = threading.Event()
            def transfer_segment(a,b):
                f = work/f'{a}-{b}.part'; n = counts[a]; digest = hashes[a]; committed = n
                if n == b-a+1: return
                if stop.is_set(): raise Paused()
                if abort.is_set(): raise SegmentAborted('Other segment failed.')
                with open_http(url, {'Range':f'bytes={a+n}-{b}','If-Range':info.etag}) as r:
                    if r.status != 206 or parse_range(r.headers) != (a+n,b,info.total) or strong_etag(r.headers) != info.etag or resource_key(r.geturl()) != info.identity:
                        raise DownloadError('Server returned a different or invalid range; partials retained.')
                    if content_length(r.headers) not in (None,b-a+1-n): raise DownloadError('Range length mismatch.')
                    with f.open('ab') as out:
                        try:
                            while n < b-a+1:
                                if stop.is_set(): raise Paused()
                                if abort.is_set(): raise SegmentAborted('Other segment failed.')
                                buf = read_http(r,min(CHUNK,b-a+1-n))
                                if not buf: raise TransientError('Incomplete range response.')
                                limiter.wait(len(buf),stop,abort)
                                self.global_limiter.wait(len(buf),stop,abort)
                                out.write(buf); digest.update(buf); n += len(buf)
                                if n-committed >= 1024*1024 and n < b-a+1:
                                    checkpoint(f,out,n,digest); committed = n
                                with plock:
                                    worker = threading.get_ident()
                                    workers[worker] = workers.get(worker, 0) + len(buf)
                                    counts[a] = n
                                    report_segments()
                            if read_http(r,1):
                                # Preserve only the previously committed prefix.
                                out.truncate(committed); out.flush(); os.fsync(out.fileno())
                                raise DownloadError('Oversized range response.')
                        except BaseException:
                            # If the final boundary was reached but not validated, leave the prior checkpoint.
                            if n < b-a+1: checkpoint(f,out,n,digest)
                            raise
                        else:
                            checkpoint(f,out,n,digest)
            def segment(a,b):
                try:
                    return transfer_segment(a,b)
                except SegmentAborted:
                    raise
                except Exception as e:
                    abort.set()
                    # Even if another segment reports a permanent error, retain a throttle signal.
                    if isinstance(e, TransientError) and (e.status in (429,503) or e.retry_after):
                        with self.lock:
                            host = urllib.parse.urlsplit(url).hostname
                            delay = max(2**row['retry_count'],e.retry_after)
                            self.host_cooldown[host] = max(self.host_cooldown.get(host,0),time.monotonic()+delay)
                    raise
            with cf.ThreadPoolExecutor(max_workers=max(1,min(len(ranges),row['connections']//(2**row['retry_count'])))) as pool:
                futures = [pool.submit(segment,a,b) for a,b in ranges]
                error = None
                for future in cf.as_completed(futures):
                    try: future.result()
                    except SegmentAborted:
                        continue
                    except Exception as e:
                        if error is None: error = e
                        elif isinstance(e, TransientError) and isinstance(error, TransientError) and e.retry_after > error.retry_after: error = e
                        elif isinstance(error, TransientError) and isinstance(e, (DownloadError,OSError)) and not isinstance(e, TransientError): error = e
                        abort.set()
                if stop.is_set(): raise Paused()
                if error: raise error
            parts = [work/f'{a}-{b}.part' for a,b in ranges]
        else:
            # No validated range support: restart from byte zero, never append.
            f = work/'single.part'
            if f.is_symlink(): raise DownloadError('Unsafe partial file.')
            if info.total is not None: require_space(target.parent, 2*info.total)
            with (stream.pop() if stream else open_http(url)) as r:
                if r.status != 200: raise DownloadError('Unexpected single-stream response.')
                total = content_length(r.headers)
                if info.total is not None and total != info.total: raise DownloadError('File size changed during probe.')
                if resource_key(r.geturl()) != info.identity or (info.etag and strong_etag(r.headers) != info.etag): raise DownloadError('File identity changed during probe.')
                n = 0
                with f.open('wb') as out:
                    try:
                        while True:
                            if stop.is_set(): raise Paused()
                            buf = read_http(r,CHUNK)
                            if not buf: break
                            limiter.wait(len(buf),stop)
                            self.global_limiter.wait(len(buf),stop)
                            out.write(buf); n += len(buf)
                            self._update_progress(id,n,total,started,0)
                    finally:
                        out.flush(); os.fsync(out.fileno())
                if total is not None and n != total: raise TransientError('Incomplete file response.')
                info = Probe(total,info.etag,False,info.identity)
            parts = [f]
        # Transition under the same lock used by pause, preventing finalization after a successful pause request.
        with self.lock:
            if stop.is_set() or (row['stop_at'] is not None and time.time() >= row['stop_at']): raise Paused()
            self._set(id,state='verifying')
        merged = work/'final.tmp'
        if merged.is_symlink(): raise DownloadError('Unsafe staging path.')
        # Never truncate a stage that might still be hard-linked to a previously
        # published file. Unlink our own directory entry, then create exclusively.
        if merged.exists():
            if not stat.S_ISREG(merged.stat().st_mode): raise DownloadError('Unsafe staging path.')
            merged.unlink()
        require_space(target.parent, sum(part.stat().st_size for part in parts))
        sha = hashlib.sha256(); size = 0
        with merged.open('xb') as out:
            for part in parts:
                with part.open('rb') as inp:
                    while buf := inp.read(CHUNK):
                        sha.update(buf); out.write(buf); size += len(buf)
            out.flush(); os.fsync(out.fileno())
        digest = sha.hexdigest()
        if info.total is not None and size != info.total: raise DownloadError('Final file length mismatch.')
        if row['expected_hash'] and digest != row['expected_hash']: raise DownloadError('SHA-256 mismatch. File not published.')
        # Commit the verified identity before publishing. A crash after linking
        # but before setting completed can now be reconciled on next startup.
        self._set(id, publish_hash=digest, publish_size=size)
        # Hard link atomically creates a destination only if absent. No unsafe overwrite fallback.
        try: os.link(merged,target)
        except FileExistsError: raise DownloadError('Destination appeared during transfer; original file untouched.') from None
        except OSError as e:
            if e.errno in (errno.ENOSPC, getattr(errno,'EDQUOT',-1), errno.EACCES, errno.EPERM, errno.EROFS): raise DownloadError(disk_error(e)) from None
            raise DownloadError('Filesystem cannot safely publish via hard link; partials retained.') from None
        if os.name != 'nt':
            try:
                fd = os.open(target.parent,os.O_RDONLY)
                try: os.fsync(fd)
                finally: os.close(fd)
            except OSError: pass
        self._set(id,state='completed',downloaded=size,total=info.total if info.total is not None else size,actual_hash=digest,error=None,scheduled_at=None,stop_at=None,retry_at=None,publish_hash=None,publish_size=None)
        with self.lock:
            self.traffic.completed()
            self.finished.append(id)
        try: shutil.rmtree(work)
        except OSError: pass

    def close(self):
        with self.lock:
            if self.closed: return
            self.db.execute("""UPDATE downloads SET restore_state=state WHERE saved_source=1
                AND vault_digest IS NOT NULL AND state IN ('downloading','probing','verifying')""")
            self.db.commit()
            self.closed = True
            self._scheduler_stop.set()
            for id,stop in self.stops.items(): stop.set()
            workers = list(self.workers.values())
        self._scheduler.join()
        for worker in workers: worker.join()
        with self.lock:
            self.traffic.flush(force=True)
            self.db.close(); self._lockfile.close()
