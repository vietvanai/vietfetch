"""Native package QA, only on a disposable GitHub-hosted runner.
No user-library access, browser registration, security overrides, or auto-release.
"""
import json, os, platform, plistlib, shutil, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
from package_native import ROOT, VERSION, write_checksums
OUT=ROOT/'release-out'


def verify_registration_preview(host):
    paths = {}
    for browser in ('chrome', 'edge', 'brave', 'firefox'):
        command = [str(host), '--register-browser', browser]
        output = subprocess.run(command, capture_output=True, check=True, timeout=30).stdout
        result = json.loads(output)
        content = result['content']
        path = Path(result['manifest'])
        shared = sys.platform == 'darwin' and browser == 'brave'
        if shared and path != paths['chrome']:
            raise RuntimeError('Brave did not use the macOS Chrome host directory.')
        if (result['apply'] or result['operation'] != 'register' or (not shared and path in paths.values())
                or Path(content['path']) != host.resolve()):
            raise RuntimeError(f'Bundled host registration preview failed for {browser}.')
        paths[browser] = path
        allowed = {k: v for k, v in content.items() if k.startswith('allowed_')}
        expected = ({'allowed_extensions': ['handoff@vietfetch.local']} if browser == 'firefox'
                    else {'allowed_origins': ['chrome-extension://ckkboiobggcfgonlichhndcgfjoghban/']})
        if (content['name'] != 'com.vietfetch.handoff' or content['type'] != 'stdio'
                or allowed != expected):
            raise RuntimeError(f'Unexpected browser registration allowlist for {browser}.')


def smoke(app,host,report):
    proc=subprocess.run([str(app),'--smoke-test',str(report)],env=dict(os.environ,VF_PACKAGE_NETWORK_TEST='1'),timeout=120)
    print(report.read_text(encoding='utf-8'),flush=True)
    proc.check_returncode()
    result=json.loads(report.read_text(encoding='utf-8'))
    if 'https_ui_download' not in result.get('checks',[]) or not result.get('ok') or result.get('version') != VERSION or result.get('architecture') != platform.machine():
        raise RuntimeError('Installed application smoke failed.')
    output=subprocess.run([str(host)],input=struct.pack('=I',0),capture_output=True,timeout=30,check=True).stdout
    if len(output)<4 or struct.unpack('=I',output[:4])[0]!=len(output)-4 or json.loads(output[4:])!={'ok':False,'code':'invalid_request'}:
        raise RuntimeError('Installed host smoke failed.')
    verify_registration_preview(host)
    return result


def safe_extract(archive, dest):
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            # Both Windows and Unix path traversal checks before extraction.
            name=info.filename.replace('\\','/')
            if name.startswith('/') or ':' in name or '..' in name.split('/'):
                raise RuntimeError('Unsafe portable ZIP path.')
        z.extractall(dest)


def verify_msi(msi, work):
    if not msi.is_file():
        raise RuntimeError('Missing MSI.')
    target = work/'msi-installed'
    command = ['msiexec.exe']
    options = ['/qn', '/norestart']
    install = subprocess.run([
        *command, '/i', str(msi), *options, f'INSTALLFOLDER={target}',
        '/L*v', str(work/'msi-install.log'),
    ], timeout=120)
    if install.returncode not in (0, 3010):
        raise RuntimeError(f'MSI installation returned {install.returncode}.')
    try:
        return smoke(target/'VietFetch/VietFetch.exe', target/'VietFetchHost/VietFetchHost.exe', work/'msi.json')
    finally:
        remove = subprocess.run([
            *command, '/x', str(msi), *options, '/L*v', str(work/'msi-remove.log'),
        ], timeout=120)
        if remove.returncode not in (0, 3010):
            raise RuntimeError(f'MSI uninstall returned {remove.returncode}.')
        if (target/'VietFetch/VietFetch.exe').exists() or (target/'VietFetchHost/VietFetchHost.exe').exists():
            raise RuntimeError('MSI uninstall left app or host executable.')


def windows(work):
    base=OUT/f'VietFetch-{VERSION}-preview-windows-x64'
    portable=work/'portable';portable.mkdir()
    safe_extract(Path(str(base)+'-portable.zip'),portable)
    p=portable/'VietFetch Preview'
    portable_result=smoke(p/'VietFetch/VietFetch.exe',p/'VietFetchHost/VietFetchHost.exe',work/'portable.json')
    target=work/'installed'; sentinel=work/'untouched-download.bin'; sentinel.write_bytes(b'preserve')
    setup=Path(str(base)+'-setup.exe')
    if not setup.is_file():raise RuntimeError('Missing setup.')
    try:
        subprocess.run([str(setup),'/VERYSILENT','/SP-','/SUPPRESSMSGBOXES','/NORESTART','/TASKS=',f'/DIR={target}',f'/LOG={work / "setup.log"}'],check=True,timeout=120)
        installed_result=smoke(target/'VietFetch/VietFetch.exe',target/'VietFetchHost/VietFetchHost.exe',work/'installed.json')
    finally:
        uninstaller=target/'unins000.exe'
        if uninstaller.is_file():
            subprocess.run([str(uninstaller),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART'],check=True,timeout=120)
    if (target/'VietFetch/VietFetch.exe').exists() or (target/'VietFetchHost/VietFetchHost.exe').exists():raise RuntimeError('Uninstaller left app or host executable.')
    msi_result = verify_msi(Path(str(base)+'-setup.msi'), work)
    if sentinel.read_bytes()!=b'preserve':raise RuntimeError('Uninstall touched a file outside the app directory.')
    return {'portable':portable_result,'installed_exe':installed_result,'installed_msi':msi_result,'uninstall_app_and_host':'PASS','external_sentinel':'PASS'}


def mac(work):
    dmg=OUT/f'VietFetch-{VERSION}-preview-macos-{platform.machine()}.dmg'
    mounted=work/'mount';mounted.mkdir()
    local=work/'copied'
    subprocess.run(['hdiutil','attach','-readonly','-nobrowse','-mountpoint',str(mounted),str(dmg)],check=True,timeout=90)
    try:
        subprocess.run(['ditto',str(mounted/'VietFetch Preview'),str(local)],check=True,timeout=90)
    finally:
        subprocess.run(['hdiutil','detach',str(mounted)],check=True,timeout=90)
    info = plistlib.loads((local/'VietFetch.app/Contents/Info.plist').read_bytes())
    for key in ('CFBundleVersion', 'CFBundleShortVersionString'):
        if info.get(key) != VERSION:
            raise RuntimeError(f'Incorrect {key} in distributed application.')
    for binary in (local/'VietFetch.app/Contents/MacOS/VietFetch', local/'VietFetchHost/VietFetchHost'):
        arches = subprocess.check_output(['lipo', '-archs', str(binary)], text=True, timeout=30).split()
        if platform.machine() not in arches:
            raise RuntimeError(f'Wrong architecture for {binary.name}: {arches}')
    return {'bundle_version': VERSION, 'copied_from_dmg':smoke(local/'VietFetch.app/Contents/MacOS/VietFetch',local/'VietFetchHost/VietFetchHost',work/'copied.json')}


def main():
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted':
        raise SystemExit('This automated install/uninstall is restricted to disposable GitHub-hosted runners. Use the manual checklist locally.')
    with tempfile.TemporaryDirectory(prefix='vf-native-qa-') as work:
        if sys.platform=='win32':result=windows(Path(work))
        elif sys.platform=='darwin':result=mac(Path(work))
        else:raise SystemExit('Unsupported platform')
    (OUT/'package-qa-report.json').write_text(json.dumps({'ok':True,'version':VERSION,'architecture':platform.machine(),'checks':result},indent=2)+'\n',encoding='utf-8')
    write_checksums(OUT)

if __name__=='__main__':main()
