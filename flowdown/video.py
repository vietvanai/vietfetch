"""YouTube watch pages are not files. Only accept public, MP4s with audio."""
from dataclasses import dataclass
from importlib import import_module
import subprocess
import time
import unicodedata
import math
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


HEIGHTS = (144,240,360,480,720,1080,1440,2160)
GONE = 'This video was removed or is no longer available.'
PRIVATE = 'This video is private or restricted.'
LIVE = 'Live or upcoming videos cannot be saved.'
PROTECTED = 'Protected video cannot be saved.'
LIMIT = 'No compatible video within this resolution limit.'
REFUSED = 'The video server declined this download.'
VERIFY = 'Video or audio is missing or unreadable.'
MERGE_FAILED = 'Could not combine video and audio.'
NETWORK = 'Network connection failed.'


def converter():
    if getattr(sys,'frozen',False):
        tool = Path(sys._MEIPASS)/('ffmpeg.exe' if sys.platform=='win32' else 'ffmpeg')
        return str(tool) if tool.is_file() else None
    return shutil.which('ffmpeg')


def title_name(title, key):
    """Keep the folder and extension under desktop control, even on Windows."""
    from .engine import suggested_name
    from urllib.parse import quote
    safe = ''.join(' ' if unicodedata.category(c).startswith('C') else c for c in title)
    safe = re.sub(r'\s+', ' ', safe).strip(' .')
    safe = safe.encode('utf-8')[:126].decode('utf-8','ignore').rstrip(' .')
    if not safe:
        return 'YouTube-'+key+'.mp4'
    return suggested_name('https://local/'+quote(safe+'.mp4',safe=''))


@dataclass(frozen=True)
class Variant:
    height: int
    size: int | None
    separate: bool


@dataclass(frozen=True)
class Inspection:
    title: str
    variants: tuple[Variant,...]


def _public(f):
    if f.get('has_drm') or f.get('is_live'):
        return False
    url=f.get('url') or ''
    if not url.startswith('https://'):
        return False
    return f.get('protocol') in ('https','m3u8_native')


def resolution(f):
    """Match the short edge on portrait videos, e.g. 720x1280 is 720p."""
    h,w=f.get('height'),f.get('width')
    if type(h) is not int or h<=0:
        return 0
    return min(h,w) if type(w) is int and w>0 else h


def plans(formats, merge):
    """yt-dlp orders formats from least to most preferred. Never return a silent stream."""
    public=[f for f in formats if _public(f)]
    audio=[f for f in public if f.get('protocol')=='https' and f.get('vcodec')=='none'
           and f.get('ext') in ('m4a','webm') and f.get('acodec') not in (None,'none')]
    companion=next((f for f in reversed(audio) if f['ext']=='m4a'),audio[-1] if audio else None)
    choices={}
    for f in public:
        height=resolution(f)
        if type(height) is not int or not 0<height<=2160 or f.get('vcodec') in (None,'none'):
            continue
        # VP9 picture-only tracks can be remuxed to MP4 locally with AAC audio.
        # Never give a complete WebM file an MP4 extension or select silent video.
        vp9=(merge and f.get('ext')=='webm' and f.get('protocol')=='https'
             and f.get('acodec')=='none' and str(f.get('vcodec')).split('.')[0] in ('vp9','vp09'))
        if not vp9 and f.get('ext')!='mp4':
            continue
        if f['protocol']=='m3u8_native' and not merge:
            continue
        if f.get('acodec') not in (None,'none'):
            pair=(f,)
        elif merge and companion is not None and f.get('acodec')=='none' and f['protocol']=='https':
            pair=(f,companion)
        else:
            continue
        # At equal height keep native MP4 first, then VP9, then HLS.
        priority=0 if f['protocol']=='m3u8_native' else (1 if vp9 else 2 if len(pair)==2 else 3)
        if height not in choices or priority>=choices[height][0]:
            choices[height]=(priority,pair)
    return [choices[h][1] for h in sorted(choices,reverse=True)]


def variants(formats,merge):
    result=[]
    for pair in plans(formats,merge):
        sizes=[f.get('filesize') or f.get('filesize_approx') for f in pair]
        # Some catalogues use a placeholder, NaN, infinity or zero for an unknown size.
        size=int(sum(sizes)) if all(type(x) in (int,float) and 1<=x<=2**53-1
                                     and math.isfinite(x) for x in sizes) else None
        if size and size>=2**53:
            size=None
        result.append(Variant(resolution(pair[0]),size,len(pair)>1))
    return tuple(result)


def selection(height,merge,selected=None):
    if height and height not in HEIGHTS:
        raise ValueError('Invalid video height.')
    def choose(ctx):
        from .engine import DownloadError
        choices=plans(ctx['formats'],merge)
        for pair in choices:
            primary=pair[0]
            if height and resolution(primary)>height:
                continue
            if selected:
                selected(pair)
            if len(pair)==1:
                yield primary
            else:
                yield dict(format_id='+'.join(f['format_id'] for f in pair),ext='mp4',
                           requested_formats=list(pair),protocol='+'.join(f['protocol'] for f in pair),
                           height=primary['height'],vcodec=primary['vcodec'],acodec=pair[1]['acodec'])
            return
        raise DownloadError(LIMIT if choices else UNAVAILABLE)
    return choose


def failure(exc):
    # Do not expose extractor URLs, tokens or third-party error messages in the queue.
    text=str(exc).lower()
    if 'private video' in text or 'members-only' in text or 'age-restricted' in text:
        return PRIVATE
    if any(s in text for s in ('sign in','login required','confirm you','not a bot')):
        return SIGN_IN
    if 'drm' in text or 'protected by' in text:
        return PROTECTED
    if 'video unavailable' in text or 'removed' in text or 'no longer available' in text or 'terminated' in text or 'has been deleted' in text:
        return GONE
    if any(s in text for s in ('http error 401','http error 403','http error 429','forbidden','too many requests')):
        return REFUSED
    if any(s in text for s in ('timed out','getaddrinfo','network is unreachable','connection reset',
                               'connection aborted','temporary failure','http error 502','http error 503','http error 504')):
        return NETWORK
    if 'unable to download webpage' in text and 'http error' not in text:
        return NETWORK
    if 'ffmpeg' in text or 'postprocessing' in text:
        return MERGE_FAILED
    return UNAVAILABLE


def allowed(info):
    from .engine import DownloadError
    if info.get('is_live') or info.get('live_status') in ('is_live','is_upcoming'):
        raise DownloadError(LIVE)
    if info.get('has_drm'):
        raise DownloadError(PROTECTED)
    if info.get('availability') in ('private','premium_only','subscriber_only','needs_auth'):
        raise DownloadError(PRIVATE)


def inspect_video(key):
    from .engine import DownloadError
    if not re.fullmatch('[A-Za-z0-9_-]{11}',key):
        raise DownloadError(INVALID)
    try:
        ydl = import_module('yt_dlp').YoutubeDL
        options = dict(quiet=True,no_warnings=True,logger=Quiet(),cachedir=False,
                       noplaylist=True,js_runtimes=runtime(),socket_timeout=12,retries=1,
                       extractor_retries=1,skip_download=True)
        with ydl(options) as client:
            info = client.extract_info('https://www.youtube.com/watch?v='+key,download=False)
        if not info or info.get('id')!=key:
            raise DownloadError(UNAVAILABLE)
        allowed(info)
        choices=variants(info.get('formats') or [],bool(converter()))
        if not choices:
            raise DownloadError(UNAVAILABLE)
        title=' '.join(str(info.get('title') or key).split())[:160]
        return Inspection(title,choices)
    except DownloadError:
        raise
    except ImportError:
        raise DownloadError(MISSING) from None
    except Exception as exc:
        raise DownloadError(failure(exc)) from None


class Quiet:
    def debug(self,*args,**kwargs): pass
    warning = error = debug


def process_media(tool,path,stop,output=None):
    """Decode a short sample of both tracks, or remux local HLS / convert Opus audio."""
    from .engine import DownloadError,Paused
    if stop.is_set():
        raise Paused()
    args=[tool,'-nostdin','-v','error','-xerror','-protocol_whitelist','file',
          '-format_whitelist','mov,mpegts','-i',str(path),'-map','0:V:0','-map','0:a:0']
    if output:
        args+=['-c:v','copy','-c:a','aac','-b:a','160k','-n',str(output)]
    else:
        args+=['-t','2','-abort_on','empty_output_stream','-f','null','-']
    error=MERGE_FAILED if output else VERIFY
    try:
        with subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as proc:
            try:
                deadline=time.monotonic()+(7200 if output else 25)
                while proc.poll() is None:
                    if stop.wait(.1):
                        raise Paused()
                    if time.monotonic()>=deadline:
                        raise DownloadError(error)
                if proc.returncode:
                    raise DownloadError(error)
            finally:
                if proc.poll() is None:
                    proc.kill()
    except OSError:
        raise DownloadError(error) from None


def download(key,work,progress,stop,height=0):
    from .engine import DownloadError,Paused
    if stop.is_set():
        raise Paused()
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}',key):
        raise DownloadError(INVALID)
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
    expected = None
    def selected(pair):
        nonlocal expected
        from .engine import require_space
        if stop.is_set():
            raise Paused()
        sizes = [stream.get('filesize') for stream in pair]
        expected = sum(sizes) if all(type(n) is int and n > 0 for n in sizes) else None

        if expected:
            # Input tracks and local merge / verified copy can coexist.
            require_space(work,expected*2)

    def hook(data):
        if stop.is_set():
            raise Paused()
        if data.get('status') in ('downloading','finished'):
            stream = data.get('filename') or ''
            received[stream] = max(received.get(stream,0),data.get('downloaded_bytes') or 0)
            done = sum(received.values())
            # Count the two network streams together. Never use the first
            # stream's total or charge a remuxed output as a second download.
            total = expected if merged else data.get('total_bytes')
            progress(done, total if total and done <= total else None)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        path = Path(tmp)/'video.mp4'
        options = dict(format=selection(height,bool(merged),selected),merge_output_format='mp4',
                       ffmpeg_location=merged,overwrites=False,allow_unplayable_formats=False,
                       outtmpl=str(path).replace('%','%%'),noplaylist=True,quiet=True,no_warnings=True,
                       logger=Quiet(),cachedir=False,js_runtimes=runtimes,progress_hooks=[hook],
                       socket_timeout=15,retries=1,extractor_retries=1,fixup='never',nopart=True,
                       skip_unavailable_fragments=False,match_filter=lambda info,**kw:allowed(info))
        try:
            with ydl(options) as client:
                item = client.extract_info('https://www.youtube.com/watch?v='+key,download=True)
            if not item or item.get('id')!=key or item.get('has_drm') or not path.is_file():
                raise DownloadError(UNAVAILABLE)
            allowed(item)
            if stop.is_set():
                raise Paused()
            streams=item.get('requested_formats') or []
            if not streams and item.get('filesize') and item['filesize']!=path.stat().st_size:
                raise DownloadError(VERIFY)
            if merged and (item.get('protocol')=='m3u8_native' or any(s.get('ext')=='webm' for s in streams)):
                final=Path(tmp)/'combined.mp4'
                process_media(merged,path,stop,final)
                path=final
            with path.open('rb') as fp:
                if fp.read(12)[4:8]!=b'ftyp' or path.stat().st_size<32:
                    raise DownloadError(VERIFY)
            if merged:
                process_media(merged,path,stop)
        except (DownloadError,Paused):
            raise
        except Exception as exc:
            if stop.is_set():
                raise Paused() from None
            reason=failure(exc)
            # Retry only transient transport failures through the existing queue
            # policy. Refusal, authentication and rights errors are terminal.
            if reason==NETWORK:
                from .engine import TransientError
                raise TransientError(NETWORK) from None
            raise DownloadError(reason) from None
        if stop.is_set():
            raise Paused()
        path.replace(dest)
        return dest
