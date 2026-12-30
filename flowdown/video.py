"""YouTube watch pages are not files. Only accept public, MP4s with audio."""
from importlib import import_module
from pathlib import Path
import sys
import re
from urllib.parse import urlsplit,parse_qs
import tempfile
import shutil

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


HEIGHTS = (360,480,720,1080,1440,2160)


def converter():
    if getattr(sys,'frozen',False):
        tool = Path(sys._MEIPASS)/('ffmpeg.exe' if sys.platform=='win32' else 'ffmpeg')
        return str(tool) if tool.is_file() else None
    return shutil.which('ffmpeg')


def selection(height, merge):
    if height and height not in HEIGHTS:
        raise ValueError('Invalid video height.')
    cap = f'[height<={height}]' if height else ''
    single = 'best[ext=mp4][protocol=https][vcodec!=none][acodec!=none]'+cap
    if not merge:
        return single
    # Never publish a silent fallback. Require an audio stream for adaptive MP4.
    return ('bestvideo[ext=mp4][protocol=https]'+cap+
            '+bestaudio[ext=m4a][protocol=https]/'+single)


def available(formats, merge):
    public = [f for f in formats if f.get('protocol')=='https' and not f.get('has_drm')]
    audio = merge and any(f.get('ext')=='m4a' and f.get('acodec') not in (None,'none') for f in public)
    return sorted({f['height'] for f in public if f.get('height') in HEIGHTS
                   and f.get('ext')=='mp4' and f.get('vcodec') not in (None,'none') and
                   (audio or f.get('acodec') not in (None,'none'))},reverse=True)


def failure(exc):
    text = str(exc).lower()
    if 'sign in' in text or 'login required' in text:
        return SIGN_IN
    if 'timed out' in text or 'unable to download webpage' in text or 'getaddrinfo' in text:
        return 'Network connection failed.'
    if 'ffmpeg' in text or 'postprocessing' in text:
        return 'Could not combine video and audio.'
    return UNAVAILABLE


def inspect_video(key):
    from .engine import DownloadError
    if not re.fullmatch('[A-Za-z0-9_-]{11}',key):
        raise DownloadError(INVALID)
    try:
        ydl = import_module('yt_dlp').YoutubeDL
        options = dict(quiet=True,no_warnings=True,logger=Quiet(),cachedir=False,
                       noplaylist=True,js_runtimes=runtime(),socket_timeout=12,retries=1,
                       extractor_retries=1,skip_download=True,ignore_no_formats_error=True)
        with ydl(options) as client:
            info = client.extract_info('https://www.youtube.com/watch?v='+key,download=False)
        if info.get('id')!=key or info.get('is_live') or info.get('has_drm'):
            raise DownloadError(UNAVAILABLE)
        heights = available(info.get('formats') or [],bool(converter()))
        if not heights:
            raise DownloadError(UNAVAILABLE)
        return str(info.get('title') or key)[:160],heights
    except ImportError:
        raise DownloadError(MISSING) from None
    except Exception as exc:
        raise DownloadError(failure(exc)) from None


class Quiet:
    def debug(self,*args,**kwargs): pass
    warning = error = debug


def download(key,work,progress,stop,height=0):
    from .engine import DownloadError,Paused
    try:
        ydl = import_module('yt_dlp').YoutubeDL
        runtimes = runtime()
    except ImportError:
        raise DownloadError(MISSING) from None
    dest = work/'video.part'
    if dest.is_symlink():
        raise DownloadError('Unsafe partial file.')
    merged = converter()
    received = {}
    def hook(data):
        if stop.is_set():
            raise Paused()
        if data.get('status') in ('downloading','finished'):
            stream = data.get('filename') or ''
            received[stream] = max(received.get(stream,0),data.get('downloaded_bytes') or 0)
            progress(sum(received.values()),data.get('total_bytes') if not merged else None)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        path = Path(tmp)/'video.mp4'
        options = dict(format=selection(height,bool(merged)),merge_output_format='mp4',
                       ffmpeg_location=merged,overwrites=False,allow_unplayable_formats=False,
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
            if not item.get('requested_formats') and item.get('filesize') and item['filesize']!=path.stat().st_size:
                raise DownloadError(UNAVAILABLE)
        except Exception as exc:
            if stop.is_set():
                raise Paused() from None
            raise DownloadError(failure(exc)) from None
        path.replace(dest)
        return dest
