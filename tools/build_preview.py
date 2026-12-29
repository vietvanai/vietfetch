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
# The registration script remains an explicit Python-based per-user action.
integration=ROOT/'dist'/'browser-integration'
if integration.exists(): shutil.rmtree(integration)
shutil.copytree(ROOT/'browser',integration/'browser',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
shutil.copytree(ROOT/'flowdown',integration/'flowdown',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
(integration/'tools').mkdir(); shutil.copy2(ROOT/'tools/register_browser.py',integration/'tools/register_browser.py')
shutil.copy2(ROOT/'launch_host.py',integration/'launch_host.py')
shutil.copy2(ROOT/'docs/BROWSER_SETUP.md',integration/'BROWSER_SETUP.md')
shutil.copy2(ROOT/'docs/RELEASE_CHECKLIST.md',ROOT/'dist'/'RELEASE_CHECKLIST.md')

# A fresh build ID links binary smoke and packaging.
(ROOT/'dist'/'build-provenance.json').write_text(json.dumps({
    'build_id': uuid.uuid4().hex, 'platform': sys.platform,
    'architecture': platform.machine(), 'version': VERSION, 'channel':'RC3',
    'developer_id_signed': sys.platform=='darwin' and bool(signer),
},indent=2)+'\n',encoding='utf-8')
