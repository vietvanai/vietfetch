"""Explicit per-user native host registration. Default is a read-only preview.
No automatic browser installation, admin writes, or wildcard extension IDs.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import sys
import tempfile
ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from flowdown.browser_bridge import HOST
from flowdown.storage import app_data

BROWSERS = ('chrome', 'edge', 'brave', 'chromium', 'firefox')
WINDOWS = {'chrome': r'Google\Chrome', 'edge': r'Microsoft\Edge', 'brave': r'BraveSoftware\Brave-Browser', 'chromium': 'Chromium', 'firefox': 'Mozilla'}
MAC = {'chrome': 'Google/Chrome', 'edge': 'Microsoft Edge', 'brave': 'BraveSoftware/Brave-Browser', 'chromium': 'Chromium', 'firefox': 'Mozilla'}
LINUX = {'chrome': 'google-chrome', 'edge': 'microsoft-edge', 'brave': 'BraveSoftware/Brave-Browser', 'chromium': 'chromium'}


def extension_id(browser):
    if browser == 'firefox':
        return json.loads((ROOT/'browser/firefox/manifest.json').read_text(encoding='utf-8'))['browser_specific_settings']['gecko']['id']
    key = json.loads((ROOT/'browser/chromium/manifest.json').read_text(encoding='utf-8'))['key']
    return ''.join(chr(97 + int(n, 16)) for n in hashlib.sha256(base64.b64decode(key, validate=True)).hexdigest()[:32])


def manifest(browser, host, ext=None):
    ext = ext or extension_id(browser)
    result = {'name': HOST, 'description': 'VietFetch link handoff (preview)', 'path': str(host), 'type': 'stdio'}
    if browser == 'firefox':
        if ext != extension_id(browser):
            raise ValueError('Use the supplied Firefox preview extension ID.')
        result['allowed_extensions'] = [ext]
    else:
        if not re.fullmatch('[a-p]{32}', ext):
            raise ValueError('Expected a 32-character Chromium extension ID.')
        result['allowed_origins'] = [f'chrome-extension://{ext}/']
    return result


def location(browser, platform=None, home=None, config=None, data=None):
    platform = platform or sys.platform
    home = Path(home or Path.home())
    if platform == 'win32':
        return Path(data or app_data())/'native-messaging'/browser/(HOST+'.json'), 'Software\\'+WINDOWS[browser]+'\\NativeMessagingHosts\\' + HOST
    if platform == 'darwin':
        # Brave on macOS reads the per-user Chrome host registry.
        if browser == 'brave': browser = 'chrome'
        return home/'Library'/'Application Support'/MAC[browser]/'NativeMessagingHosts'/(HOST+'.json'), None
    if browser == 'firefox':
        return home/'.mozilla'/'native-messaging-hosts'/(HOST+'.json'), None
    return Path(config or os.environ.get('XDG_CONFIG_HOME', str(home/'.config')))/LINUX[browser]/'NativeMessagingHosts'/(HOST+'.json'), None


def _atomic(path, value, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix='.vietfetch-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(value)
        os.chmod(temp,mode)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)


def verify_existing(path, expected):
    if path.is_symlink():
        raise ValueError('Refusing symlinked native host configuration.')
    if path.exists():
        # No silent overwrite of a different installation or extension allowlist.
        if json.loads(path.read_text(encoding='utf-8')) != expected:
            raise ValueError('A different registration exists. Review and remove it manually before changing it.')
        return True
    return False


def _registry(key, path, remove=False, check=False):
    import winreg
    # Browsers consult both views on 64-bit Windows. Use the same path in each available view.
    views=(winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY)
    for view in views:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_READ|view) as k:
                try: current,kind=winreg.QueryValueEx(k,'')
                except FileNotFoundError: raise ValueError('An existing registry key has no host path.') from None
                if kind != winreg.REG_SZ or not isinstance(current,str) or Path(current).resolve()!=path.resolve():raise ValueError('Registry points to a different installation.')
        except FileNotFoundError:pass
    if check:return
    for view in views:
        if remove:
            try:winreg.DeleteKeyEx(winreg.HKEY_CURRENT_USER,key,view,0)
            except FileNotFoundError:pass
        else:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_SET_VALUE|view) as k:
                winreg.SetValueEx(k,'',0,winreg.REG_SZ,str(path))


def shared_owners(path, browser, exists, remove):
    # Keep ownership metadata outside NativeMessagingHosts. A pre-upgrade
    # manifest without metadata belongs to Chrome, never silently adopt it.
    record = app_data()/'native-messaging'/'mac-chrome-owners.json'
    if record.is_symlink():
        raise ValueError('Refusing symlinked host ownership record.')
    owners = {'chrome'} if exists else set()
    if exists and record.exists():
        saved = json.loads(record.read_text(encoding='utf-8'))
        if not isinstance(saved, list) or not all(x in ('chrome','brave') for x in saved):
            raise ValueError('Invalid Chrome/Brave registration record.')
        owners = set(saved)
    if remove:
        owners.discard(browser)
    else:
        owners.add(browser)
    if owners:
        _atomic(record, json.dumps(sorted(owners)).encode())
    else:
        if exists: path.unlink()
        record.unlink(missing_ok=True)
    return owners


def main(argv=None, *, installed_host=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('browser',choices=BROWSERS)
    if installed_host is None:
        parser.add_argument('--host',type=Path,help='Absolute path to packaged console native host. Required on Windows.')
    parser.add_argument('--extension-id',help='Actual unpacked Chromium ID, if different from bundled ID.')
    parser.add_argument('--apply',action='store_true',help='Perform per-user registration; otherwise preview only.')
    parser.add_argument('--remove',action='store_true',help='Remove only an exact matching registration; combine with --apply.')
    args=parser.parse_args(argv)
    explicit_host = installed_host or getattr(args, 'host', None)
    try:
        if explicit_host is None and sys.platform=='win32':
            raise ValueError('Build native host first and supply --host with the VietFetchHost.exe path.')
        # Source-only launcher for POSIX. Absolute interpreter/source paths; no shell evaluation of URLs.
        host=explicit_host.expanduser().resolve() if explicit_host else (app_data()/'native-messaging'/'vietfetch-host').resolve()
        if explicit_host and (not host.is_file() or (sys.platform=='win32' and host.suffix.lower()!='.exe') or (sys.platform!='win32' and not os.access(host,os.X_OK))):
            raise ValueError('Choose an existing executable host.')
        path,registry=location(args.browser)
        expected=manifest(args.browser,host,args.extension_id)
        shared = sys.platform == 'darwin' and args.browser in ('brave','chrome')
        print(json.dumps({'shared_with': ('chrome' if args.browser=='brave' else 'brave') if shared else None, 'operation':'remove' if args.remove else 'register','manifest':str(path),'registry':registry,'content':expected,'apply':args.apply},indent=2))
        if not args.apply:return 0
        exists=verify_existing(path,expected)
        if registry:_registry(registry,path,check=True)
        if args.remove:
            if registry:_registry(registry,path,remove=True)
            if shared:
                remaining = shared_owners(path, args.browser, exists, True)
                if remaining: print('Kept shared registration for ' + ', '.join(sorted(remaining)))
            elif exists:path.unlink()
        else:
            if explicit_host is None:
                # Keep shared launcher for other registered browsers on uninstall.
                script='#!/bin/sh\nexec '+shlex.quote(sys.executable)+' '+shlex.quote(str(ROOT/'launch_host.py'))+' "$@"\n'
                if host.is_symlink() or (host.exists() and host.read_text()!=script):
                    raise ValueError('A different source host exists; review it manually.')
                _atomic(host,script.encode(),0o700)
            if shared: shared_owners(path, args.browser, exists, False)
            if not exists:_atomic(path,(json.dumps(expected,indent=2)+'\n').encode())
            if registry:_registry(registry,path)
        print('Updated shared Chrome/Brave registration.' if shared else 'Registration updated.')
    except (OSError,ValueError) as error:
        print(str(error),file=sys.stderr);return 1
    return 0


if __name__=='__main__':raise SystemExit(main())
