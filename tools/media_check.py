"""Build, download, mux and decode controlled audio/video fixtures with the real tools.
Only the remote catalogue and protocol filter are substituted for loopback testing.
"""
import functools
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch
from imageio_ffmpeg import get_ffmpeg_exe
from yt_dlp import YoutubeDL
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from flowdown.engine import Engine
from flowdown import video


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        binary=str(root/('ffmpeg.exe' if os.name=='nt' else 'ffmpeg'))
        shutil.copy2(get_ffmpeg_exe(),binary)
        def run(*args):
            subprocess.run([binary,'-nostdin','-v','error',*args],check=True,timeout=20)
        run('-f','lavfi','-i','testsrc2=size=640x360:rate=25','-t','2','-c:v','mpeg4',str(root/'img.mp4'))
        run('-f','lavfi','-i','anullsrc','-t','2','-c:a','aac',str(root/'silence.m4a'))
        server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=tmp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin=f'http://127.0.0.1:{server.server_port}/'
        def catalogue(client,url,download):
            assert url=='https://www.youtube.com/watch?v=VfDemo12345' and download
            return client.process_ie_result(dict(id='VfDemo12345',title='Offline test',
                webpage_url=url,extractor='fixture',extractor_key='Fixture',duration=2,formats=[
                    dict(format_id='a',url=origin+'silence.m4a',ext='m4a',vcodec='none',acodec='aac'),
                    dict(format_id='v',url=origin+'img.mp4',ext='mp4',vcodec='mpeg4',acodec='none',height=360,width=640)
                ]),download=True)
        engine=Engine(root/'db')
        target=root/'sample.mp4'
        formats=video.selection
        try:
            with patch.object(YoutubeDL,'extract_info',catalogue),patch.object(video,'converter',return_value=binary),patch.object(
                video,'selection',side_effect=lambda h,m:formats(h,m).replace('protocol=https','protocol=http')):
                key=engine.add('https://www.youtube.com/watch?v=VfDemo12345',target,video_height=720)
                deadline=time.monotonic()+50
                while time.monotonic()<deadline:
                    row=engine._get(key)
                    if row['state'] in ('completed','error','needs_link'):
                        break
                    time.sleep(.1)
                assert row['state']=='completed',row['error']
                assert row['video_height']==720 and row['downloaded']==target.stat().st_size
                run('-i',str(target),'-map','0:v:0','-map','0:a:0','-f','null','-')
                print('PASS: controlled adaptive download, mux and decode',target.stat().st_size)
        finally:
            engine.close()
            server.shutdown()
            server.server_close()


if __name__=='__main__':
    main()
