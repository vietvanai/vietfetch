"""YouTube watch pages are not files. Only accept public, single-file MP4s."""
from importlib import import_module
from pathlib import Path
import sys
import re
from urllib.parse import urlsplit,parse_qs
import tempfile

SIGN_IN = 'YouTube requests sign-in. Use its official download option. VietFetch does not read browser cookies.'
UNAVAILABLE = 'Public MP4 with audio unavailable. Check the video or use the official download option.'
INVALID = 'Enter a single YouTube video link.'
MISSING = 'Video support missing. Reinstall the full VietFetch package.'


def video_id(url):
    parsed = urlsplit(url)
    if parsed.hostname not in ('youtube.com','www.youtube.com','m.youtube.com','youtu.be','music.youtube.com'):
        return None
    path = parsed.path.strip('/')
    if parsed.hostname=='youtu.be':
        key = path
    elif path=='watch':
        key = parse_qs(parsed.query).get('v',[''])[0]
    elif path.startswith(('shorts/','embed/','live/')):
        key = path.split('/',1)[1]
    else:
        return None if path.endswith(('.zip','.pdf','.mp4')) else ''
    return key if re.fullmatch(r'[A-Za-z0-9_-]{11}',key) else ''


def runtime():
    if getattr(sys,'frozen',False):
        path = Path(sys._MEIPASS)/('deno.exe' if sys.platform=='win32' else 'deno')
        if not path.is_file():
            raise ImportError
        return {'deno':{'path':str(path)}}
    return {'deno':{}}


class Quiet:
    def debug(self,*args,**kwargs): pass
    warning = error = debug


def download(key,work,progress,stop):
    from .engine import DownloadError,Paused
    try:
        ydl = import_module('yt_dlp').YoutubeDL
        runtimes = runtime()
    except ImportError:
        raise DownloadError(MISSING) from None
    dest = work/'video.part'
    if dest.is_symlink():
        raise DownloadError('Unsafe partial file.')
    def hook(data):
        if stop.is_set():
            raise Paused()
        if data.get('status') in ('downloading','finished'):
            progress(data.get('downloaded_bytes') or 0,data.get('total_bytes'))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        path = Path(tmp)/'video.mp4'
        options = dict(format='best[ext=mp4][protocol=https][vcodec!=none][acodec!=none]',
                       outtmpl=str(path).replace('%','%%'),noplaylist=True,quiet=True,no_warnings=True,
                       logger=Quiet(),cachedir=False,js_runtimes=runtimes,progress_hooks=[hook],
                       socket_timeout=15,retries=1,extractor_retries=1,fixup='never',nopart=True,
                       match_filter=lambda info,**kw:'Unavailable' if info.get('is_live') or info.get('has_drm') else None)
        try:
            with ydl(options) as client:
                item = client.extract_info('https://www.youtube.com/watch?v='+key,download=True)
            if not item or item.get('id')!=key or item.get('has_drm') or not path.is_file():
                raise DownloadError(UNAVAILABLE)
            with path.open('rb') as fp:
                if fp.read(12)[4:8]!=b'ftyp' or path.stat().st_size<32:
                    raise DownloadError(UNAVAILABLE)
            if item.get('filesize') and item['filesize']!=path.stat().st_size:
                raise DownloadError(UNAVAILABLE)
        except Exception as exc:
            if stop.is_set():
                raise Paused() from None
            if 'sign in' in str(exc).lower():
                raise DownloadError(SIGN_IN) from None
            raise DownloadError(UNAVAILABLE) from None
        path.replace(dest)
        return dest
