"""Build a preview on the target OS (requires PyInstaller)."""
import subprocess, sys, shutil, json, platform, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from flowdown import __version__ as VERSION
ASSETS=ROOT/'flowdown/assets'
if sys.platform not in ('win32','darwin'):
    raise SystemExit('Build this preview on the target Windows or macOS system.')
if (ROOT/'dist').exists():
    raise SystemExit('Move the existing dist directory out of the project before a clean build.')
icon = ASSETS/'VietFetch.ico' if sys.platform == 'win32' else ROOT/'branding/icons/icon-1024.png'
cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--windowed','--collect-data','certifi','--onedir','--name','VietFetch','--icon',str(icon),'--add-data',f'{ASSETS}:flowdown/assets']
from imageio_ffmpeg import get_ffmpeg_exe
ffmpeg=ROOT/'build-tools'/('ffmpeg.exe' if sys.platform=='win32' else 'ffmpeg')
ffmpeg.parent.mkdir(exist_ok=True)
source=(ROOT/'ffmpeg-source/ffmpeg') if sys.platform=='darwin' else Path(get_ffmpeg_exe())
shutil.copy2(source,ffmpeg)
if '--enable-nonfree' in subprocess.check_output([str(ffmpeg),'-version'],text=True):
    raise RuntimeError('Cannot package a non-redistributable FFmpeg build.')
subprocess.run([str(ffmpeg),'-version'],check=True)
cmd.extend(['--add-binary',f'{ffmpeg}:.'])
deno = shutil.which('deno')
if not deno:
    raise RuntimeError('Deno required for the video package')
cmd.extend(['--hidden-import','yt_dlp','--collect-all','yt_dlp_ejs','--add-binary',f'{deno}:.'])
if sys.platform == 'darwin':
    from tools.mac_signing import identity, verify
    signer = identity()
    if signer:
        cmd.extend(['--codesign-identity',signer])
    cmd += ['--osx-bundle-identifier', 'com.vietfetch.downloadmanager', '--hidden-import', 'pystray._darwin']
    # Set Finder metadata before PyInstaller creates the ad-hoc bundle signature.
    subprocess.run(['pyi-makespec', *cmd[5:], str(ROOT/'launch.py')], cwd=ROOT, check=True)
    spec = ROOT/'VietFetch.spec'
    source = spec.read_text(encoding='utf-8')
    marker = 'bundle_identifier='
    if source.count(marker) != 1:
        raise RuntimeError('Unexpected PyInstaller macOS specification.')
    info = {'CFBundleVersion': VERSION, 'CFBundleShortVersionString': VERSION}
    spec.write_text(source.replace(marker, f'info_plist={info!r}, {marker}'), encoding='utf-8')
    subprocess.run(cmd[:5]+[str(spec)], cwd=ROOT, check=True)
else:
    cmd += ['--hidden-import', 'pystray._win32']
    subprocess.run(cmd+[str(ROOT/'launch.py')],cwd=ROOT,check=True)
# Keep native messaging stdout binary and separate from the windowed app.
host_cmd = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--console', '--onedir', '--name', 'VietFetchHost']
if sys.platform=='darwin' and signer:
    host_cmd.extend(['--codesign-identity',signer])
for family in ('chromium', 'firefox'):
    host_cmd += ['--add-data', f"{ROOT/'browser'/family/'manifest.json'}:browser/{family}"]
subprocess.run(host_cmd + [str(ROOT/'launch_host.py')], cwd=ROOT, check=True)

if sys.platform=='darwin' and signer:
    verify(ROOT/'dist/VietFetch.app',signer)
    verify(ROOT/'dist/VietFetchHost/VietFetchHost',signer)

# Ship the exact extension source and registration instructions with the preview.
# All setup operations use the packaged host, without requiring a system Python.
integration=ROOT/'dist'/'browser-integration'
if integration.exists(): shutil.rmtree(integration)
shutil.copytree(ROOT/'browser',integration/'browser',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
shutil.copytree(ROOT/'flowdown',integration/'flowdown',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
(integration/'tools').mkdir(); shutil.copy2(ROOT/'tools/register_browser.py',integration/'tools/register_browser.py')
shutil.copy2(ROOT/'launch_host.py',integration/'launch_host.py')
shutil.copy2(ROOT/'docs/BROWSER_SETUP.md',integration/'BROWSER_SETUP.md')
shutil.copy2(ROOT/'docs/RC10.md',integration/'HUONG-DAN-RC10.md')
if sys.platform=='darwin':
    notice='FFmpeg n8.1.4, unmodified source https://github.com/FFmpeg/FFmpeg/tree/b591b1fc0f69af869a2462963b96ef8aeeb456b6\n'
    shutil.copy2(ROOT/'tools/ffmpeg_mac.sh',integration/'ffmpeg_mac.sh')
    shutil.copy2(ROOT/'ffmpeg-source/COPYING.LGPLv2.1',integration/'COPYING.LGPLv2.1')
else:
    notice=('FFmpeg from imageio-ffmpeg 0.6.0. Build flags and license follow.\n'
            'Upstream source https://ffmpeg.org/releases/ and https://github.com/imageio/imageio-ffmpeg/tree/v0.6.0\n')
(integration/'FFmpeg.txt').write_text(notice
    +subprocess.check_output([str(ffmpeg),'-version'],text=True)
    +subprocess.check_output([str(ffmpeg),'-L'],text=True,stderr=subprocess.STDOUT),encoding='utf-8')
shutil.copy2(ROOT/'docs/RELEASE_CHECKLIST.md',ROOT/'dist'/'RELEASE_CHECKLIST.md')

# A fresh build ID links binary smoke and packaging.
(ROOT/'dist'/'build-provenance.json').write_text(json.dumps({
    'build_id': uuid.uuid4().hex, 'platform': sys.platform,
    'architecture': platform.machine(), 'version': VERSION, 'channel':'RC10',
    'developer_id_signed': sys.platform=='darwin' and bool(signer),
},indent=2)+'\n',encoding='utf-8')
