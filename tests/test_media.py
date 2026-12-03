from functools import partial
from io import BytesIO
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest

from flowdown.engine import DownloadError
from flowdown.media import (
    MediaHTTPError, MediaProgress, MediaTools, download_video, media_command,
    media_url, parse_media_progress, read_media_output,
)


class MediaTests(unittest.TestCase):
    def test_progress_and_http_error_keep_only_safe_fields(self):
        self.assertEqual(parse_media_progress('vf-progress:1024|NA|2048|512|2'),
                         MediaProgress('downloading', 1024, 2048, 512, 2))
        self.assertEqual(parse_media_progress('vf-progress:NaN|inf|NA|-1|NA'),
                         MediaProgress('downloading'))
        self.assertIsNone(parse_media_progress('https://fixture.invalid/private?token=not-logged'))
        updates, error = [], []
        read_media_output(BytesIO(
            b'WARNING: HTTP Error 404\n'
            b'vf-status:processing\n'
            b'ERROR: HTTPS request failed: HTTP Error 403: Forbidden at https://fixture.invalid/?secret=fixture\n'
        ), updates.append, error)
        self.assertEqual(updates, [MediaProgress('processing')])
        self.assertEqual(error, [403])

    def test_video_url_ignores_playlist_and_validates_id(self):
        expected = 'https://www.youtube.com/watch?v=aqz-KE-bpKQ'
        for value in (
            expected + '&list=arbitrary',
            'https://youtu.be/aqz-KE-bpKQ?t=21',
            'https://www.youtube.com/shorts/aqz-KE-bpKQ',
        ):
            self.assertEqual(media_url(value), expected)
        for value in (
            'https://www.youtube.com/playlist?list=arbitrary',
            'https://www.youtube.com/watch?v=short',
            'https://youtu.be/aqz-KE-bpKQ/other',
            'https://www.youtube.com.invalid/watch?v=aqz-KE-bpKQ',
            'file:///tmp/video.mp4', 'https://a:b@example.invalid/video.mpd',
        ):
            with self.subTest(value=value), self.assertRaises(DownloadError):
                media_url(value)

    def test_command_disables_external_config_and_never_contains_url(self):
        url = 'https://www.youtube.com/watch?v=aqz-KE-bpKQ'
        tools = MediaTools(Path('/Tools/yt-dlp'), Path('/Tools/ffmpeg'), Path('/Tools/ffprobe'), Path('/Tools/node'))
        command = media_command(url, 720, tools)
        self.assertNotIn(url, command)
        self.assertIn('--ignore-config', command)
        self.assertIn('--no-plugin-dirs', command)
        self.assertIn('--no-remote-components', command)
        self.assertIn('--no-playlist', command)
        self.assertEqual(command[-2:], ['--batch-file', '-'])
        self.assertIn('[height<=720]', command[command.index('--format') + 1])
        with self.assertRaises(DownloadError):
            media_command(url, 720, MediaTools(tools.yt_dlp, tools.ffmpeg, tools.ffprobe, None))

    def test_refuses_existing_target_and_pre_cancel(self):
        with TemporaryDirectory() as folder:
            target = Path(folder)/'clip.mp4'
            target.write_bytes(b'keep')
            with self.assertRaises(DownloadError):
                download_video('https://example.invalid/clip.m3u8', target, 720, Event())
            self.assertEqual(target.read_bytes(), b'keep')
            target.unlink()
            cancelled = Event()
            cancelled.set()
            self.assertFalse(download_video('https://example.invalid/clip.m3u8', target, 720, cancelled))
            self.assertFalse(target.exists())


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        if self.path == '/denied.mp4':
            self.send_error(403)
        else:
            super().do_GET()


@unittest.skipUnless(os.getenv('VIETFETCH_MEDIA_E2E') == '1', 'Requires real media tools')
class RealMediaTests(unittest.TestCase):
    def test_download_real_mp4_hls_and_dash(self):
        ffmpeg = shutil.which('ffmpeg')
        ffprobe = shutil.which('ffprobe')
        self.assertIsNotNone(ffmpeg)
        self.assertIsNotNone(ffprobe)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            fixture = root/'source'
            fixture.mkdir()
            source = fixture/'clip.mp4'
            subprocess.run(
                [ffmpeg, '-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i',
                 'color=c=teal:size=320x180:rate=25', '-f', 'lavfi', '-i', 'sine=frequency=440',
                 '-t', '2', '-c:v', 'libx264', '-c:a', 'aac',
                 '-pix_fmt', 'yuv420p', str(source)],
                check=True, timeout=20,
            )
            subprocess.run(
                [ffmpeg, '-hide_banner', '-loglevel', 'error', '-i', str(source), '-c', 'copy',
                 '-f', 'hls', '-hls_list_size', '0', str(fixture/'stream.m3u8')],
                check=True, timeout=20,
            )
            subprocess.run(
                [ffmpeg, '-hide_banner', '-loglevel', 'error', '-i', str(source), '-c', 'copy',
                 '-f', 'dash', '-init_seg_name', 'init-$RepresentationID$.m4s',
                 '-media_seg_name', 'chunk-$RepresentationID$-$Number%05d$.m4s', 'stream.mpd'],
                cwd=fixture, check=True, timeout=20,
            )
            with ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=fixture)) as server:
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    origin = f'http://127.0.0.1:{server.server_port}'
                    for source_name in ('clip.mp4', 'stream.m3u8', 'stream.mpd'):
                        with self.subTest(source=source_name):
                            output = root/(source_name+'.mp4')
                            updates = []
                            self.assertTrue(download_video(
                                f'{origin}/{source_name}', output, 720, Event(), progress=updates.append,
                            ))
                            self.assertTrue(any(item.stage == 'downloading' and item.downloaded
                                                for item in updates))
                            self.assertEqual(updates[-1].stage, 'verifying')
                            if source_name == 'stream.mpd':
                                self.assertIn(MediaProgress('processing'), updates)
                            contents = subprocess.check_output(
                                [ffprobe, '-v', 'error', '-show_entries', 'stream=height',
                                 '-of', 'csv=p=0', str(output)],
                                text=True, timeout=15,
                            )
                            self.assertIn('180', contents.splitlines())
                            self.assertTrue(any('audio' in line for line in subprocess.check_output(
                                [ffprobe, '-v', 'error', '-show_entries', 'stream=codec_type',
                                 '-of', 'csv=p=0', str(output)], text=True, timeout=15,
                            ).splitlines()))
                    manifest = fixture/'stream.m3u8'
                    broken = manifest.read_text().replace('stream0.ts', 'missing-segment.ts')
                    self.assertIn('missing-segment.ts', broken)
                    (fixture/'broken.m3u8').write_text(broken)
                    missing = root/'incomplete.mp4'
                    with self.assertRaises(DownloadError):
                        download_video(f'{origin}/broken.m3u8', missing, 720, Event())
                    self.assertFalse(missing.exists())
                    with self.assertRaises(MediaHTTPError) as denied:
                        download_video(f'{origin}/denied.mp4', root/'denied.mp4', 720, Event())
                    self.assertEqual(denied.exception.status, 403)
                    self.assertFalse((root/'denied.mp4').exists())
                    self.assertFalse(list(root.glob('.vietfetch-video-*')))
                finally:
                    server.shutdown()
                    worker.join()
