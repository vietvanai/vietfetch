"""Fail if the selected runner is not running the intended native Python architecture."""
import os, platform, tkinter
expected = os.environ.get('TARGET_ARCH')
actual = platform.machine().lower()
normalized = {'amd64':'x64','x86_64':'x64','aarch64':'arm64'}.get(actual, actual)
print(platform.platform(), platform.machine(), 'Tk', tkinter.TkVersion)
if expected and normalized != expected:
    raise SystemExit(f'Expected {expected}, got {normalized}')
