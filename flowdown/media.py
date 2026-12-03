"""Run an installed media downloader in a per-download staging directory."""
from dataclasses import dataclass
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from .engine import DownloadError, validate_url

HEIGHTS = (360, 480, 720, 1080)
YOUTUBE_HOSTS = frozenset(('youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be'))
VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}')


def is_youtube_page(url):
    try:
        return urlsplit(url).hostname in YOUTUBE_HOSTS
    except ValueError:
        return False


def needs_media_dialog(url):
    try:
        return is_youtube_page(url) or urlsplit(url).path.lower().endswith(('.m3u8', '.mpd'))
    except ValueError:
        return False


def media_url(url):
    url = validate_url(url)
    parts = urlsplit(url)
    if parts.hostname in YOUTUBE_HOSTS:
        if parts.hostname == 'youtu.be':
            video_id = parts.path.lstrip('/')
        elif parts.path == '/watch':
            video_id = parse_qs(parts.query).get('v', [''])[0]
        elif parts.path.startswith('/shorts/'):
            video_id = parts.path.removeprefix('/shorts/')
        else:
            video_id = ''
        if not VIDEO_ID.fullmatch(video_id):
            raise DownloadError('Choose the link of one YouTube video.')
        return 'https://www.youtube.com/watch?v=' + video_id
    if not parts.path.lower().endswith(('.mp4', '.m3u8', '.mpd')):
        raise DownloadError('Use a YouTube video link or a direct MP4, HLS or DASH URL.')
    return url


@dataclass(frozen=True)
class MediaTools:
    yt_dlp: Path
    ffmpeg: Path
    ffprobe: Path
    node: Path | None

    @classmethod
    def installed(cls):
        # Ignore relative PATH entries and the Windows current-directory lookup.
        search = [Path(part) for part in os.get_exec_path() if Path(part).is_absolute()]
        if sys.platform == 'darwin':
            search.extend((Path('/opt/homebrew/bin'), Path('/usr/local/bin')))
        found = {}
        for name in ('yt-dlp', 'ffmpeg', 'ffprobe', 'node'):
            binary = name + '.exe' if os.name == 'nt' else name
            candidate = next((folder/binary for folder in search
                              if (folder/binary).is_file() and os.access(folder/binary, os.X_OK)), None)
            found[name] = candidate
        missing = [name for name in ('yt-dlp', 'ffmpeg', 'ffprobe') if not found[name]]
        if missing:
            raise DownloadError('Video tools not found on PATH: ' + ', '.join(missing))
        return cls(found['yt-dlp'], found['ffmpeg'], found['ffprobe'], found['node'])


@dataclass(frozen=True)
class MediaProgress:
    stage: str
    downloaded: float | None = None
    total: float | None = None
    speed: float | None = None
    eta: float | None = None


class MediaHTTPError(DownloadError):
    def __init__(self, status):
        self.status = status
        super().__init__(f'The source server returned HTTP {status}.')


def parse_media_progress(line):
    if line == 'vf-status:processing':
        return MediaProgress('processing')
    if not line.startswith('vf-progress:'):
        return None
    fields = line.removeprefix('vf-progress:').split('|')
    if len(fields) != 5:
        return None

    def number(value):
        try:
            parsed = float(value)
        except ValueError:
            return None
        return parsed if math.isfinite(parsed) and parsed >= 0 else None

    downloaded, total, estimate, speed, eta = map(number, fields)
    return MediaProgress('downloading', downloaded, total or estimate, speed, eta)


def read_media_output(pipe, progress, failure):
    for raw in iter(lambda: pipe.readline(8192), b''):
        line = raw.decode('utf-8', errors='replace').strip()
        if progress is not None and (update := parse_media_progress(line)) is not None:
            progress(update)
        if line.startswith('ERROR:'):
            match = re.search(r'HTTP Error ([45][0-9]{2})\b', line)
            if match:
                failure[:] = [int(match[1])]


def media_command(url, height, tools):
    if height not in HEIGHTS:
        raise DownloadError('Choose a supported video quality.')
    if is_youtube_page(url) and tools.node is None:
        raise DownloadError('YouTube video downloads require Node.js on PATH.')
    resolution = f'height<={height}' if is_youtube_page(url) else f'height<=?{height}'
    command = [
        str(tools.yt_dlp), '--ignore-config', '--no-plugin-dirs', '--no-playlist', '--playlist-items', '1',
        '--socket-timeout', '15', '--retries', '2', '--fragment-retries', '2', '--abort-on-unavailable-fragments',
        '--no-remote-components', '--no-js-runtimes',
        '--progress', '--newline', '--progress-delta', '0.25',
        '--progress-template',
        'download:vf-progress:%(progress.downloaded_bytes)s|%(progress.total_bytes)s|'
        '%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s',
        '--progress-template', 'postprocess:vf-status:processing',
        '--ffmpeg-location', str(tools.ffmpeg),
        '--use-extractors', 'youtube,generic',
        '--format', f'bv[ext=mp4][{resolution}]+ba[ext=m4a]/b[ext=mp4][{resolution}]',
        '--merge-output-format', 'mp4', '--remux-video', 'mp4', '--output', 'media.%(ext)s',
    ]
    if tools.node is not None and is_youtube_page(url):
        command += ['--js-runtimes', f'node:{tools.node}']
    return command + ['--batch-file', '-']


def stop_process(process):
    if process.poll() is not None:
        return
    if os.name == 'nt':
        taskkill = Path(os.environ.get('SystemRoot', r'C:\Windows'))/'System32/taskkill.exe'
        try:
            subprocess.run(
                [str(taskkill), '/PID', str(process.pid), '/T', '/F'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8,
                creationflags=subprocess.CREATE_NO_WINDOW, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=8)


def download_video(url, target, height, cancel, tools=None, *, progress=None):
    """Return whether a complete video was published. Never replace an existing file."""
    url = media_url(url)
    target = Path(target).expanduser().absolute()
    if target.suffix.lower() != '.mp4' or not target.parent.is_dir():
        raise DownloadError('Choose an existing folder and an MP4 filename.')
    if os.path.lexists(target):
        raise DownloadError('Destination already exists. Choose another filename.')
    if cancel.is_set():
        return False
    tools = tools or MediaTools.installed()
    command = media_command(url, height, tools)
    flags = ({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {'start_new_session': True})
    with TemporaryDirectory(prefix='.vietfetch-video-', dir=target.parent) as work:
        failure = []
        with subprocess.Popen(
            command, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, **flags,
        ) as process:
            reader = Thread(target=read_media_output, args=(process.stdout, progress, failure), daemon=True)
            reader.start()
            try:
                try:
                    process.stdin.write((url + '\n').encode('utf-8'))
                    process.stdin.close()
                except BrokenPipeError:
                    pass
                while process.poll() is None and not cancel.wait(0.2):
                    pass
            finally:
                stop_process(process)
                reader.join()
            if cancel.is_set():
                return False
            if process.returncode != 0:
                if failure:
                    raise MediaHTTPError(failure[-1])
                raise DownloadError('Could not finish the video. Verify the link and update the video tools.')
        if progress is not None:
            progress(MediaProgress('verifying'))
        staged = Path(work)/'media.mp4'
        if staged.is_symlink() or not staged.is_file() or not staged.stat().st_size:
            raise DownloadError('No complete MP4 file was produced at the selected quality.')
        probe = subprocess.run(
            [str(tools.ffprobe), '-v', 'error', '-select_streams', 'v:0',
             '-show_entries', 'stream=height', '-of', 'csv=p=0', str(staged)],
            capture_output=True, text=True, timeout=20, **flags,
        )
        if probe.returncode or not probe.stdout.strip().isdigit():
            raise DownloadError('The downloaded file has no readable video track.')
        if int(probe.stdout.strip()) > height:
            raise DownloadError('The source exceeds the selected maximum resolution.')
        # Same-volume hard link publishes without a race that could overwrite a user file.
        if cancel.is_set():
            return False
        try:
            os.link(staged, target)
        except FileExistsError:
            raise DownloadError('Destination already exists. Choose another filename.') from None
        except OSError:
            raise DownloadError('Could not safely publish the MP4 in the selected folder.') from None
    return True
