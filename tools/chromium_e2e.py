"""Real browser-to-desktop download acceptance in a disposable profile."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Thread
from time import monotonic, sleep
import tkinter as tk
from tkinter import ttk

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'tests')]
from flowdown.app import App
from flowdown.engine import Engine
from tools.register_browser import HOST, extension_id, location
from test_engine import DATA, SHA, Server
from test_ui import descendants


def wait_gui(root, predicate, label):
    deadline = monotonic() + 15
    while monotonic() < deadline:
        root.update()
        if predicate():
            return
        sleep(0.025)
    raise AssertionError(f'Desktop timeout: {label}')


def button(window, name):
    return next(widget for widget in descendants(window)
                if isinstance(widget, ttk.Button) and widget.cget('text') == name)


def dialog(root, title):
    return next((widget for widget in root.winfo_children()
                 if isinstance(widget, tk.Toplevel) and widget.title() == title), None)


def handoff(app, enable):
    app.browser_button.invoke()
    app.root.update()
    window = dialog(app.root, 'Browser')
    button(window, 'Enable handoff' if enable else 'Disable handoff').invoke()
    assert (app.bridge is not None) == enable, 'Desktop handoff did not enter the expected state'
    button(window, 'Close').invoke()
    app.root.update()


def registration(tmp, args, cleanup):
    home = tmp/'home'
    home.mkdir()
    data = tmp/'data'
    config = tmp/'config'
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), XDG_DATA_HOME=str(data),
               XDG_CONFIG_HOME=str(config), LOCALAPPDATA=str(data))
    if sys.platform == 'darwin':
        library = home/'Library/Application Support/FlowDown'
    else:
        library = data/'FlowDown'
    browser = 'chrome' if args.host else 'chromium'
    cmd = ([str(args.host.resolve()), '--register-browser', browser] if args.host
           else [sys.executable, str(ROOT/'tools/register_browser.py'), browser])

    def run_registration(*flags):
        subprocess.run(cmd + list(flags), env=env, timeout=20, check=True, stdout=subprocess.DEVNULL)

    run_registration('--apply')
    cleanup.callback(run_registration, '--remove', '--apply')
    manifest, registry = location(browser, home=home, data=library, config=config)
    profile = tmp/'profile'
    if not registry:
        profile_hosts = profile/'NativeMessagingHosts'
        profile_hosts.mkdir(parents=True)
        shutil.copyfile(manifest, profile_hosts/(HOST+'.json'))
    return env, library, profile


def verify(page, app, engine, server, target):
    def check_status(expected):
        page.get_by_role('button', name='Check connection').click()
        expect(page.locator('#status')).to_contain_text(expected)

    def offer(value, expected):
        page.locator('#url').fill(value)
        page.get_by_role('button', name='Review in VietFetch').click()
        expect(page.locator('#status')).to_contain_text(expected)

    def review():
        wait_gui(app.root, lambda: dialog(app.root, 'Review browser link'), 'review link')
        return dialog(app.root, 'Review browser link')

    expect(page.locator('h1')).to_have_text('VietFetch')
    check_status('Open VietFetch')
    handoff(app, True)
    check_status('Connected. You can send a link.')
    print('Browser native messaging connects only after desktop opt-in.', flush=True)

    url = f'http://127.0.0.1:{server.server_port}/file'
    offer('file:///fixture.txt', 'direct HTTP(S)')
    assert not engine.list() and not server.requested
    offer(url, 'Link received.')
    button(review(), 'Cancel').invoke()
    app.root.update()
    assert not engine.list() and not server.requested
    print('Unsupported links and cancelled requests never start a download.', flush=True)

    offer(url, 'Link received.')
    window = review()
    entries = [widget for widget in descendants(window) if isinstance(widget, ttk.Entry)]
    assert entries[0].get() == url and entries[1].get() == ''
    assert not engine.list() and not server.requested
    entries[1].insert(0, str(target))
    entries[2].insert(0, SHA)
    button(window, 'Add and download').invoke()
    wait_gui(app.root, lambda: any(row['state'] == 'completed' for row in engine.list()), 'verified download')
    with target.open('rb') as file:
        assert sha256(file.read()).hexdigest() == SHA
    assert target.read_bytes() == DATA
    print(f'Confirmed transfer matched the fixture SHA-256 {SHA}.', flush=True)

    handoff(app, False)
    check_status('Open VietFetch')
    print('Disabling handoff invalidates the browser connection.', flush=True)


def exercise_download_event(context, app, engine, server):
    handoff(app, True)
    count = len(engine.list())
    page = context.new_page()
    origin = f'http://127.0.0.1:{server.server_port}'
    page.route(
        f'{origin}/browser-qa',
        lambda route: route.fulfill(
            content_type='text/html',
            body='<a href="/file" download="browser-copy.bin">Download fixture</a>',
        ),
    )
    page.goto(f'{origin}/browser-qa')
    with page.expect_download() as pending:
        page.get_by_role('link', name='Download fixture').click()
    wait_gui(app.root, lambda: dialog(app.root, 'Review browser link'), 'automatic offer')
    window = dialog(app.root, 'Review browser link')
    url = next(widget for widget in descendants(window) if isinstance(widget, ttk.Entry))
    assert url.get() == f'{origin}/file'
    button(window, 'Cancel').invoke()
    app.root.update()
    assert len(engine.list()) == count
    with pending.value.path().open('rb') as file:
        assert sha256(file.read()).hexdigest() == SHA
    handoff(app, False)
    print('Real Chromium download produced an automatic offer and completed independently.', flush=True)


def exercise_video_button(context, app, engine, server):
    handoff(app, True)
    count = len(engine.list())
    page = context.new_page()
    origin = f'http://127.0.0.1:{server.server_port}'
    page.route(
        f'{origin}/video-qa',
        lambda route: route.fulfill(content_type='text/html', body='<main>Video fixture</main>'),
    )
    page.goto(f'{origin}/video-qa')
    overlay = page.get_by_role('button', name='Tải với VietFetch')
    expect(overlay).to_have_count(0)
    page.evaluate("""() => {
        const video = document.createElement('video');
        video.style.cssText = 'width:480px;height:270px';
        video.preload = 'none';
        video.src = '/clip.mp4?fixture=1';
        document.querySelector('main').append(video);
    }""")
    expect(overlay).to_be_visible()
    overlay.evaluate('(button) => button.click()')
    app.root.update()
    assert dialog(app.root, 'Review browser link') is None
    overlay.click()
    wait_gui(app.root, lambda: dialog(app.root, 'Review browser link'), 'overlay handoff')
    window = dialog(app.root, 'Review browser link')
    url = next(widget for widget in descendants(window) if isinstance(widget, ttk.Entry))
    assert url.get() == f'{origin}/clip.mp4?fixture=1'
    expect(page.get_by_role('status')).to_have_text('Xác nhận trong VietFetch.')
    button(window, 'Cancel').invoke()
    app.root.update()
    assert len(engine.list()) == count

    page.locator('video').evaluate("(video) => {video.src = URL.createObjectURL(new Blob()); video.load();}")
    expect(overlay).to_have_count(0)

    watch = 'https://www.youtube.com/watch?v=localTest00'
    page.route(
        'https://www.youtube.com/watch?**',
        lambda route: route.fulfill(
            content_type='text/html',
            body='<video style="width:480px;height:270px" preload="none"></video>',
        ),
    )
    page.goto(watch + '&list=fixture&tracking=fixture')
    expect(overlay).to_be_visible()
    page.evaluate("""() => {
        history.pushState(null, '', '/shorts/localTest01?tracking=fixture');
        document.dispatchEvent(new Event('yt-navigate-finish'));
    }""")
    overlay.click()
    wait_gui(app.root, lambda: dialog(app.root, 'Video'), 'YouTube overlay handoff')
    window = dialog(app.root, 'Video')
    url = next(widget for widget in descendants(window) if isinstance(widget, ttk.Entry))
    assert url.get() == 'https://www.youtube.com/watch?v=localTest01'
    window.destroy()
    app.root.update()
    assert len(engine.list()) == count
    page.close()
    handoff(app, False)
    print('Chromium video overlay hands off direct media and YouTube page URLs only on a real click.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', type=Path, help='Built VietFetch console host')
    parser.add_argument('--browser-executable', type=Path, help='Override Playwright Chrome for Testing')
    args = parser.parse_args()
    if sys.platform in ('win32', 'darwin'):
        if not args.host or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
            parser.error('Native acceptance needs a built host and a disposable hosted runner.')
    elif not args.host and not args.browser_executable:
        installed = shutil.which('chromium')
        if installed:
            args.browser_executable = Path(installed)

    with tempfile.TemporaryDirectory(prefix='vf-browser-qa-') as tmp, ExitStack() as cleanup:
        folder = Path(tmp).resolve()
        env, library, profile = registration(folder, args, cleanup)
        server = cleanup.enter_context(Server())
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        cleanup.callback(worker.join, 5)
        cleanup.callback(server.shutdown)
        root = tk.Tk()
        cleanup.callback(root.destroy)
        engine = Engine(library)
        cleanup.callback(engine.close)
        app = App(root, engine, 'en', 'light')
        root.update()

        # A disposable fixture pregrants access for the real browser tests.
        # The shipped manifest stays opt-in.
        extension_dir = folder/'chromium-fixture'
        shutil.copytree(ROOT/'browser/chromium', extension_dir)
        manifest_path = extension_dir/'manifest.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        manifest['permissions'].extend(manifest.pop('optional_permissions'))
        manifest['host_permissions'] = manifest.pop('optional_host_permissions')
        manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
        extension = str(extension_dir)
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                str(profile), executable_path=args.browser_executable, headless=False,
                env=env, chromium_sandbox=True, timeout=30_000, args=[
                    '--disable-extensions-except='+extension, '--load-extension='+extension,
                    '--disable-background-networking', '--disable-sync',
                    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1',
                ],
            )
            try:
                page = context.new_page()
                page.set_default_timeout(12_000)
                page.goto(f'chrome-extension://{extension_id("chrome")}/popup.html')
                verify(page, app, engine, server, folder/'verified.bin')
                exercise_download_event(context, app, engine, server)
                exercise_video_button(context, app, engine, server)
            finally:
                context.close()
    print('Real browser acceptance passed.', flush=True)


if __name__ == '__main__':
    main()
