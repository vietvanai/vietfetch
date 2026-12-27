"""One opt-in shutdown per desktop session. No persistent timer or forced exit."""
import os
import subprocess
import sys


def shutdown_command(platform):
    if platform == 'win32':
        return [os.path.join(os.environ['SystemRoot'], 'System32', 'shutdown.exe'), '/s', '/t', '0']
    if platform == 'darwin':
        return ['/usr/bin/osascript', '-e', 'tell application "System Events" to shut down']
    if platform.startswith('linux'):
        return ['/usr/bin/systemctl', 'poweroff']
    raise OSError('Unsupported platform')


def request_shutdown():
    subprocess.run(shutdown_command(sys.platform), check=True, timeout=15,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class FinishPlan:
    allowed = {'queued','scheduled','downloading','probing','verifying','retry_wait'}

    def __init__(self, rows):
        self.targets = {r['id'] for r in rows if r['state'] != 'completed'}
        self.known = {r['id'] for r in rows}

    def check(self, rows, busy):
        current = {r['id']: r for r in rows}
        if not self.targets or not self.targets.issubset(current) or current.keys() - self.known:
            return 'cancel'
        for key in self.targets:
            row = current[key]
            if row['repeat_days'] or row['error'] and row['state'] == 'completed':
                return 'cancel'
            if row['state'] not in self.allowed and row['state'] != 'completed':
                return 'cancel'
        if busy or any(r['state'] != 'completed' for r in rows):
            return 'wait'
        return 'ready'
