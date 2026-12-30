"""Package an already-smoked native preview; never publish it."""
from __future__ import annotations
import argparse, hashlib, json, os, platform, shutil, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from flowdown import __version__ as VERSION


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def binaries(dist, target):
    if target == 'win32':
        return dist/'VietFetch/VietFetch.exe', dist/'VietFetchHost/VietFetchHost.exe'
    if target == 'darwin':
        return dist/'VietFetch.app/Contents/MacOS/VietFetch', dist/'VietFetchHost/VietFetchHost'
    raise ValueError('Package on Windows or macOS only.')


def require_smoke(dist, target, arch):
    build = json.loads((dist/'build-provenance.json').read_text(encoding='utf-8'))
    smoke = json.loads((dist/'native-smoke-report.json').read_text(encoding='utf-8'))
    if (not build.get('build_id') or build.get('platform') != target or
        build.get('architecture') != arch or build.get('version') != VERSION or
        smoke.get('build_id') != build['build_id'] or smoke.get('version') != VERSION or
        smoke.get('architecture') != arch or smoke.get('ok') is not True or
        smoke.get('host_invalid_frame') != 'PASS'):
        raise RuntimeError('Missing or mismatched native smoke evidence.')
    app, host = binaries(dist, target)
    if digest(app) != smoke.get('app_sha256') or digest(host) != smoke.get('host_sha256'):
        raise RuntimeError('Native executable changed after smoke test.')
    return smoke


def compiler():
    options = [shutil.which('ISCC.exe')]
    for env in ('ProgramFiles(x86)', 'ProgramFiles'):
        if os.environ.get(env):
            options.append(str(Path(os.environ[env])/'Inno Setup 6/ISCC.exe'))
    for candidate in options:
        if candidate and Path(candidate).is_file():
            return candidate
    raise RuntimeError('Inno Setup 6 ISCC.exe not found. Install it from the official source.')


def build_msi(stage, out):
    wix = shutil.which('wix.exe')
    if wix is None:
        raise RuntimeError('WiX CLI not found. Install WiX 5 before packaging.')
    msi = out/f'VietFetch-{VERSION}-preview-windows-x64-setup.msi'
    subprocess.run([
        wix, 'build', '-arch', 'x64', '-define', f'Version={VERSION}',
        '-bindpath', f'payload={stage}', '-bindpath', f'brand={ROOT / "flowdown/assets"}',
        '-out', str(msi), str(ROOT/'packaging/windows/VietFetch.wxs'),
    ], check=True)
    if not msi.is_file():
        raise RuntimeError('WiX did not produce the expected MSI.')
    msi.with_suffix('.wixpdb').unlink(missing_ok=True)


def copy_stage(dist, stage, root, target):
    names = ['VietFetch' if target == 'win32' else 'VietFetch.app', 'VietFetchHost', 'browser-integration']
    for name in names:
        if target == 'darwin':
            # ditto preserves bundle symlinks, permissions and resource metadata.
            subprocess.run(['ditto', str(dist/name), str(stage/name)], check=True)
        else:
            shutil.copytree(dist/name, stage/name)
    for name in ['RELEASE_CHECKLIST.md', 'native-smoke-report.json', 'build-provenance.json']:
        shutil.copy2(dist/name, stage/name)
    shutil.copy2(root/'packaging/PREVIEW_NOTICE.txt', stage/'PREVIEW_NOTICE.txt')


def write_checksums(out):
    files = sorted(p for p in out.iterdir() if p.is_file() and p.name != 'SHA256SUMS.txt')
    if not files: raise RuntimeError('No release artifacts.')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in files), encoding='ascii')


def build_dmg(source, target):
    # Disk Arbitration can briefly hold the temporary volume on hosted Macs.
    # Isolate each attempt and never replace an existing release.
    for attempt in range(4):
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            pending=Path(tmp)/'pending.dmg'
            proc=subprocess.run(['hdiutil','create','-volname','VietFetch Preview','-srcfolder',
                                 str(source),'-format','UDZO',str(pending)],
                                capture_output=True,text=True,timeout=180)
            if not proc.returncode:
                os.link(pending,target)
                return
            if 'resource busy' not in proc.stderr.lower() or attempt==3:
                raise RuntimeError('Disk image creation failed. '+proc.stderr.strip()[:400])
        print('Disk image volume is busy. Retrying on a fresh path.',flush=True)
        time.sleep(3*2**attempt)


def main():
    target, arch = sys.platform, platform.machine()
    if target == 'win32' and arch.lower() not in ('amd64', 'x86_64'):
        raise SystemExit('Windows preview is x64 only.')
    if target == 'darwin' and arch not in ('arm64', 'x86_64'):
        raise SystemExit('Unsupported macOS architecture.')
    dist, out = ROOT/'dist', ROOT/'release-out'
    require_smoke(dist, target, arch)
    if target=='darwin':
        from tools.mac_signing import identity, verify, sign_disk_image
        signer = identity()
        metadata = json.loads((dist/'build-provenance.json').read_text(encoding='utf-8'))
        if bool(signer)!=bool(metadata.get('developer_id_signed')):
            raise RuntimeError('Use the same signing configuration for build and packaging.')
        if signer:
            verify(dist/'VietFetch.app',signer)
            verify(dist/'VietFetchHost/VietFetchHost',signer)
    # Never overwrite a previous release or recursively delete user's output.
    out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='vietfetch-package-') as work:
        stage = Path(work)/'VietFetch Preview'; stage.mkdir()
        copy_stage(dist, stage, ROOT, target)
        if target == 'win32':
            with zipfile.ZipFile(out/f'VietFetch-{VERSION}-preview-windows-x64-portable.zip', 'x', zipfile.ZIP_DEFLATED) as z:
                for p in sorted(stage.rglob('*')):
                    if p.is_file(): z.write(p, p.relative_to(stage.parent))
            subprocess.run([compiler(), '/Qp', f'/DAppVersion={VERSION}', str(ROOT/'packaging/windows/VietFetch.iss')], check=True)
            if not (out/f'VietFetch-{VERSION}-preview-windows-x64-setup.exe').is_file():
                raise RuntimeError('Installer compiler did not produce the expected EXE.')
            build_msi(stage, out)
        elif target == 'darwin':
            dmg = out/f'VietFetch-{VERSION}-preview-macos-{arch}.dmg'
            build_dmg(stage.parent,dmg)
            if signer:
                sign_disk_image(dmg,signer)
            subprocess.run(['hdiutil','verify',str(dmg)], check=True)
        else:
            raise SystemExit('Package on target OS only.')
    for name in ['native-smoke-report.json', 'build-provenance.json']:
        shutil.copy2(dist/name, out/name)
    write_checksums(out)
    print('Preview package generated; native install/signing acceptance is still required.')

if __name__ == '__main__': main()
