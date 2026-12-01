"""Smoke the built native preview and stdio host before uploading artifacts."""
import json
import hashlib
import plistlib
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DIST=ROOT/'dist'

def main():
    if sys.platform=='win32':
        app=DIST/'VietFetch/VietFetch.exe'; host=DIST/'VietFetchHost/VietFetchHost.exe'
    elif sys.platform=='darwin':
        bundle = DIST/'VietFetch.app/Contents'
        app = bundle/'MacOS/VietFetch'
        host = DIST/'VietFetchHost/VietFetchHost'
        config = plistlib.loads((bundle/'Info.plist').read_bytes())
        icon = bundle/'Resources'/config['CFBundleIconFile']
        if icon.suffix != '.icns':
            icon = icon.with_suffix('.icns')
        data = icon.read_bytes()
        if data[:4] != b'icns' or int.from_bytes(data[4:8], 'big') != len(data):
            raise RuntimeError('Missing or invalid macOS bundle icon.')
    else:
        raise SystemExit('Native packaging smoke is only for Windows/macOS.')
    provenance=json.loads((DIST/'build-provenance.json').read_text(encoding='utf-8'))
    if provenance.get('platform') != sys.platform: raise RuntimeError('Build platform mismatch.')
    if (DIST/'native-smoke-report.json').exists(): raise RuntimeError('Use a clean build for smoke testing.')
    with tempfile.TemporaryDirectory(prefix='vf-package-') as tmp:
        report=Path(tmp)/'app.json'
        subprocess.run([str(app),'--smoke-test',str(report)],timeout=90,check=True)
        result=json.loads(report.read_text(encoding='utf-8'))
        if not result.get('ok'):raise RuntimeError('App smoke failed.')
        # Invalid frame is rejected without contacting real app data or network.
        child=subprocess.run([str(host)],input=struct.pack('=I',0),capture_output=True,timeout=30,check=True)
        output=child.stdout
        if len(output)<4:raise RuntimeError('Missing native-host frame.')
        n,=struct.unpack('=I',output[:4]);body=json.loads(output[4:])
        if n!=len(output)-4 or body!={'ok':False,'code':'invalid_request'}:raise RuntimeError('Invalid native-host response.')
        if result.get('architecture') != provenance.get('architecture') or result.get('version') != provenance.get('version'):
            raise RuntimeError('Smoke runtime does not match build provenance.')
        result['host_invalid_frame']='PASS'
        result['build_id']=provenance['build_id']
        for key, binary in [('app_sha256', app), ('host_sha256', host)]:
            with binary.open('rb') as f: result[key]=hashlib.file_digest(f,'sha256').hexdigest()
        (DIST/'native-smoke-report.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(result,indent=2))

if __name__=='__main__':main()
