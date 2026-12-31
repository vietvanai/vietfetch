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


def verify_wake(app,host,work):
    """Run only on the disposable VM against its own copied application."""
    import psutil
    from flowdown.engine import Engine
    from flowdown.storage import app_data
    from unittest.mock import patch
    if os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted' or not app.resolve().is_relative_to(work.resolve()):
        raise RuntimeError('Expected an isolated installation.')
    home=work/'wake-home'
    home.mkdir()
    env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),LOCALAPPDATA=str(home))
    with patch.dict(os.environ,env):
        data=app_data()
    assert data.resolve().is_relative_to(home.resolve())
    def send(action,**extras):
        body=json.dumps(dict(v=1,action=action,**extras)).encode()
        out=subprocess.run([str(host)],input=struct.pack('=I',len(body))+body,
                           capture_output=True,timeout=35,check=True,env=env).stdout
        assert out[:4]==struct.pack('=I',len(out)-4)
        return json.loads(out[4:])['code']
    offer=dict(url='https://www.youtube.com/watch?v=VfDemo12345')
    assert send('offer',**offer)=='unavailable'
    engine=Engine(data)
    try:
        engine.save_startup_options(False,True)
        engine.browser_option('browser_wake',True)
    finally:
        engine.close()
    assert send('ping')=='unavailable'
    try:
        state=send('offer',**offer)
        assert state=='queued',state
        assert send('ping')=='ready'
        print('PASS: packaged cold start after opt-in and link delivery',flush=True)
    finally:
        for proc in psutil.process_iter(['exe','cmdline']):
            try:
                if (proc.info['exe'] and Path(proc.info['exe']).resolve()==app.resolve()
                        and '--browser-wake' in (proc.info['cmdline'] or [])):
                    proc.terminate()
                    try:
                        proc.wait(timeout=15)
                    except psutil.TimeoutExpired:
                        # A child started by the short-lived native host may have
                        # exited already. Only wait on our own staged runner app.
                        if proc.is_running() and proc.status()!=psutil.STATUS_ZOMBIE:
                            print('Waiting for the isolated test app to close',flush=True)
                            proc.wait(timeout=30)
                    if proc.is_running() and proc.status()!=psutil.STATUS_ZOMBIE:
                        raise RuntimeError('Staged application still active after the wake test.')
            except psutil.NoSuchProcess:
                pass


def smoke(app,host,report):
    live=report.stem in ('installed','copied')
    env=dict(os.environ,VF_PACKAGE_NETWORK_TEST='1',VF_LIVE_PACKAGE='1' if live else '0')
    proc=subprocess.run([str(app),'--smoke-test',str(report)],env=env,timeout=300 if live else 120)
    print(report.read_text(encoding='utf-8'),flush=True)
    proc.check_returncode()
    result=json.loads(report.read_text(encoding='utf-8'))
    if not {'https_ui_download','offline_relink_ui'}.issubset(result.get('checks',[])) or not result.get('ok') or result.get('version') != VERSION or result.get('architecture') != platform.machine():
        raise RuntimeError('Installed application smoke failed.')
    output=subprocess.run([str(host)],input=struct.pack('=I',0),capture_output=True,timeout=30,check=True).stdout
    if len(output)<4 or struct.unpack('=I',output[:4])[0]!=len(output)-4 or json.loads(output[4:])!={'ok':False,'code':'invalid_request'}:
        raise RuntimeError('Installed host smoke failed.')
    verify_registration_preview(host)
    if live:
        tested=result['youtube']
        if tested.get('status')=='verified':
            assert tested['bytes']>0 and tested['full_decode'] and len(tested['sha256'])==64
            print('PACKAGED_YOUTUBE PASS',tested['bytes'],flush=True)
        else:
            print('::warning::PACKAGED_YOUTUBE NOT VERIFIED - '+tested['status'],flush=True)
        if tested['status'] in ('missing_support','decode_failed','invalid_media','merge_failed'):
            raise RuntimeError('Packaged video component failed validation')
        verify_wake(app,host,report.parent)
        result['checks'].append('cold_start_handoff')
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
    # The packaging tools use generic preview names until installation is verified.
    for artifact in OUT.glob(f'VietFetch-{VERSION}-preview-*'):
        renamed = artifact.with_name(artifact.name.replace('-preview-', '-RC10-', 1))
        if renamed.exists():
            raise FileExistsError(renamed)
        artifact.rename(renamed)
    write_checksums(OUT)
    for artifact in sorted(OUT.glob(f'VietFetch-{VERSION}-RC10-*')):
        print('RC10_VERIFIED', artifact.name, artifact.stat().st_size, flush=True)

if __name__=='__main__':main()
