"""Optional platform tray, with callbacks polled from Tk's main thread."""
from queue import Empty, SimpleQueue
import sys


class Tray:
    def __init__(self, artwork, show_label, quit_label):
        if sys.platform not in ('win32', 'darwin'):
            raise RuntimeError('The desktop tray is supported on Windows and macOS.')
        import pystray
        from PIL import Image

        self.events = SimpleQueue()
        with Image.open(artwork) as artwork_image:
            icon_image = artwork_image.convert('RGBA')
        self.icon = pystray.Icon('vietfetch', icon_image, 'VietFetch', pystray.Menu(
            pystray.MenuItem(show_label, self.request_show, default=True),
            pystray.MenuItem(quit_label, self.request_quit),
        ))

    def start(self):
        # On macOS Tk runs the native event loop. Only the Tk thread shows
        # the status item once the detached backend has queued readiness.
        self.icon.run_detached(setup=lambda _icon: self.events.put('ready'))

    def request_show(self):
        self.events.put('show')

    def request_quit(self):
        self.events.put('quit')

    def next_event(self):
        try:
            return self.events.get_nowait()
        except Empty:
            return None

    def show_icon(self):
        self.icon.visible = True

    def stop(self):
        try:
            self.icon.visible = False
        finally:
            self.icon.stop()
