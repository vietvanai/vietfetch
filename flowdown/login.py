"""Explicit per-user startup registration. No service or elevation required."""
import os
from pathlib import Path
import plistlib
import subprocess
import sys

LABEL = 'com.vietfetch.desktop'
RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'


def arguments(data_dir):
    exe = Path(sys.executable).absolute()
    args = [str(exe)]
    if not getattr(sys, 'frozen', False):
        script = Path(__file__).resolve().parents[1] / 'vietfetch_login.pyw'
        if not script.is_file():
            raise OSError('Missing login launcher')
        if sys.platform == 'win32' and exe.with_name('pythonw.exe').is_file():
            args[0] = str(exe.with_name('pythonw.exe'))
        args.append(str(script))
    return args + ['--data-dir', str(Path(data_dir).resolve())]


def registration(args):
    if sys.platform == 'win32':
        return None, subprocess.list2cmdline(args)
    if sys.platform == 'darwin':
        path = Path.home()/'Library'/'LaunchAgents'/(LABEL+'.plist')
        return path, plistlib.dumps(dict(Label=LABEL, ProgramArguments=args, RunAtLoad=True))
    if not sys.platform.startswith('linux'):
        raise OSError('Unsupported desktop')
    root = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')
    def quote(value):
        if any(ord(ch)<32 for ch in value):
            raise OSError('Invalid path')
        value = value.replace('%','%%')
        escaped = ''.join(('\\' if ch in '\\"$\x60' else '') + ch for ch in value)
        return '"' + escaped.replace('\\','\\\\') + '"'
    command = ' '.join(quote(a) for a in args)
    body = '[Desktop Entry]\nType=Application\nName=VietFetch\nTerminal=false\nExec='+command+'\n'
    return root/'autostart'/'vietfetch.desktop', body.encode('utf-8')


def configure(data_dir, enabled=None):
    """Query when enabled is None. Leave unrelated or modified entries untouched."""
    path, expected = registration(arguments(data_dir))
    if path is None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
                value, kind = winreg.QueryValueEx(key, 'VietFetch')
                if value != expected or kind != winreg.REG_SZ:
                    raise OSError('Conflicting login registration')
                present = True
        except FileNotFoundError:
            present = False
        if enabled is not None and enabled != present:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    winreg.SetValueEx(key, 'VietFetch', 0, winreg.REG_SZ, expected)
                else:
                    winreg.DeleteValue(key, 'VietFetch')
    else:
        if path.is_symlink():
            raise OSError('Conflicting login registration')
        present = path.exists()
        if present and path.read_bytes() != expected:
            raise OSError('Conflicting login registration')
        if enabled is True and not present:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as out:
                out.write(expected)
        elif enabled is False and present:
            path.unlink()
    return present if enabled is None else enabled
