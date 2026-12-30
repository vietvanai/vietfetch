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
        source=Path(__file__).resolve().parents[1]/'ffmpeg-source/ffmpeg'
        shutil.copy2(source if source.is_file() else get_ffmpeg_exe(),binary)
        def run(*args):
            subprocess.run([binary,'-nostdin','-v','error',*args],check=True,timeout=20)
        run('-f','lavfi','-i','testsrc2=size=640x360:rate=25','-t','2','-c:v','mpeg4',str(root/'img.mp4'))
        run('-f','lavfi','-i','anullsrc','-t','2','-c:a','aac',str(root/'silence.m4a'))
        subprocess.run([get_ffmpeg_exe(),'-v','error','-f','lavfi','-i','anullsrc',
                        '-t','2','-c:a','libopus',str(root/'silence.webm')],check=True,timeout=20)
        subprocess.run([get_ffmpeg_exe(),'-v','error','-i',str(root/'img.mp4'),'-i',str(root/'silence.m4a'),
                        '-c:v','libx264','-c:a','copy','-f','hls','-hls_time','1',str(root/'demo.m3u8')],
                       check=True,timeout=20)
        subprocess.run([get_ffmpeg_exe(),'-v','error','-i',str(root/'img.mp4'),
                        '-c:v','libvpx-vp9','-deadline','realtime','-cpu-used','8',str(root/'img.webm')],
                       check=True,timeout=30)
        server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=tmp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin=f'http://127.0.0.1:{server.server_port}/'
        def catalogue(client,url,download):
            assert url=='https://www.youtube.com/watch?v=VfDemo12345' and download
            if kind=='hls':
                formats=[dict(format_id='hls',protocol='m3u8_native',url=origin+'demo.m3u8',ext='mp4',
                              vcodec='avc1',acodec='aac',height=360,width=640)]
            else:
                audio='webm' if kind=='vp9' else kind
                picture='webm' if kind=='vp9' else 'mp4'
                formats=[dict(format_id='a',protocol='https',url=origin+'silence.'+audio,ext=audio,
                              vcodec='none',acodec='aac' if kind=='m4a' else 'opus'),
                         dict(format_id='v',protocol='https',url=origin+'img.'+picture,ext=picture,
                              vcodec='vp9' if kind=='vp9' else 'mpeg4',acodec='none',height=360,width=640)]
            return client.process_ie_result(dict(id='VfDemo12345',title='Offline test',
                webpage_url=url,extractor='fixture',extractor_key='Fixture',duration=2,formats=formats),download=True)
        class LocalLog(video.Quiet):
            def error(self,text,*args,**kwargs):
                print('Local media error',text,flush=True)
        engine=Engine(root/'db')
        try:
            with patch.object(video,'Quiet',LocalLog),patch.object(YoutubeDL,'extract_info',catalogue),patch.object(video,'converter',return_value=binary),patch.object(
                 video,'_public',side_effect=lambda f:f['url'].startswith(origin)):
                for kind in ('m4a','webm','hls','vp9'):
                    target=root/(kind+'.mp4')
                    key=engine.add('https://www.youtube.com/watch?v=VfDemo12345',target,video_height=720)
                    deadline=time.monotonic()+50
                    while time.monotonic()<deadline:
                        row=engine._get(key)
                        if row['state'] in ('completed','error','needs_link'):
                            break
                        time.sleep(.1)
                    assert row['state']=='completed',(kind,row['error'])
                    assert row['video_height']==720 and row['downloaded']==target.stat().st_size
                    run('-i',str(target),'-map','0:v:0','-map','0:a:0','-f','null','-')
                    print('PASS: controlled download, mux and decode',kind,target.stat().st_size,flush=True)
        finally:
            engine.close()
            server.shutdown()
            server.server_close()


if __name__=='__main__':
    main()
