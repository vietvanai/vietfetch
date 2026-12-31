"""Match private links in memory. No network, vault writes or automatic dispatch."""
from dataclasses import dataclass
import os
from pathlib import Path
import time

from . import video
from .engine import DownloadError, resource_key, source_key, validate_url

CHANGED = 'The selection changed. Preview the links again.'
LIMIT = 'Paste up to 100 links, one per line.'
EMPTY = 'Paste at least one link.'
MISMATCH = 'This link does not match the original video. Add a new task for a different file.'


@dataclass(frozen=True)
class Match:
    line: int
    status: str
    task: str = ''
    revision: float = 0
    name: str = ''
    queue: str = ''
    size: int = 0
    height: int = 0
    scheduled: bool = False
    multiple: bool = False

    @property
    def ready(self):
        return self.status == 'ready'


def check_replacement(row, url):
    # A public origin retains only the host. YouTube page aliases must
    # resolve to the original ID, even if the previous URL is no longer in RAM.
    key = video.video_id(url)
    if key == '':
        raise DownloadError(video.INVALID)
    if key or row['video_height'] or video.video_id(row['origin']) is not None:
        valid = (source_key(url) == row['source_digest'] if row['source_digest'] else
                 resource_key(url) in (row['resource_key'],row['vault_digest']))
        if not valid:
            raise DownloadError(MISMATCH)


def _collect(engine, text, scope):
    if len(text) > 1024 * 1024:
        raise DownloadError(LIMIT)
    lines = [(i, s.strip()) for i, s in enumerate(text.splitlines(), 1) if s.strip()]
    if not lines:
        raise DownloadError(EMPTY)
    if len(lines) > 100:
        raise DownloadError(LIMIT)
    wanted = set(scope) if scope is not None else None
    index, legacy = {}, {}
    for row in engine.db.execute("""SELECT id, source_digest, resource_key, vault_digest, updated, name, target, queue_name,
                downloaded, scheduled_at, video_height, mode FROM downloads
                WHERE state='needs_link' ORDER BY created DESC, rowid DESC"""):
        if wanted is None or row['id'] in wanted:
            if row['source_digest']:
                index.setdefault(row['source_digest'], []).append(row)
            else:
                for fingerprint in {row['resource_key'], row['vault_digest']} - {None}:
                    legacy.setdefault(fingerprint, []).append(row)
    seen, rows, sources = set(), [], {}
    for line, raw in lines:
        try:
            if len(raw) > 8192:
                raise DownloadError(LIMIT)
            url = validate_url(raw)
            original = resource_key(url)
            video_key = video.video_id(url)
            if video_key == '':
                raise DownloadError(video.INVALID)
            if video_key:
                url = 'https://www.youtube.com/watch?v=' + video_key
            digest = source_key(url)
        except (ValueError, DownloadError):
            rows.append(Match(line, 'invalid'))
            continue
        if digest in seen:
            rows.append(Match(line, 'repeat'))
            continue
        seen.add(digest)
        matches = index.get(digest, []) + legacy.get(original, [])
        if not matches:
            rows.append(Match(line, 'unmatched'))
        for row in matches:
            key = row['id']
            dest = Path(row['target'])
            status = 'ready'
            if key in engine.workers or (video_key and (row['mode']=='ranged' or dest.suffix.lower()!='.mp4')):
                status = 'ineligible'
            elif os.path.lexists(dest):
                status = 'exists'
            elif not dest.parent.is_dir():
                status = 'folder'
            else:
                sources[key] = url
            rows.append(Match(line, status, key, row['updated'], row['name'], row['queue_name'],
                              row['downloaded'], row['video_height'], row['scheduled_at'] is not None,
                              len(matches)>1))
    return tuple(rows), sources


def preview(engine, text, scope=None):
    with engine.lock:
        if engine.closed:
            raise DownloadError('VietFetch is closing.')
        return _collect(engine, text, scope)[0]


def apply(engine, text, selected, scope=None):
    """Commit the reviewed subset atomically. Even a future schedule stays paused."""
    with engine.lock:
        if engine.closed:
            raise DownloadError('VietFetch is closing.')
        selected = tuple(selected)
        rows, sources = _collect(engine, text, scope)
        eligible = {r.task:r for r in rows if r.ready}
        if not selected or any(eligible.get(r.task) != r for r in selected):
            raise DownloadError(CHANGED)
        ids = tuple(dict.fromkeys(r.task for r in selected))
        with engine.db:
            for task in ids:
                updated = engine.db.execute("""UPDATE downloads SET state='paused', updated=?, source_digest=?, error=NULL,
                    retry_at=NULL, retry_count=0, restore_state=NULL WHERE id=? AND state='needs_link' AND updated=?""",
                    (time.time(), source_key(sources[task]), task, eligible[task].revision))
                if updated.rowcount != 1:
                    raise DownloadError(CHANGED)
        for task in ids:
            engine.urls[task] = sources[task]
            engine.retry_deadlines.pop(task, None)
            engine.restore_candidates.pop(task, None)
        return ids
