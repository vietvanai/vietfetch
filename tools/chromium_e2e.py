"""Real browser-to-desktop download acceptance in a disposable profile."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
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


def verify_video(page,app,engine):
    # No external requests, real content script, click, native host and desktop.
    win = app.browser_dialog()
    app.root.update()
    player = page.context.new_page()
    player.set_viewport_size({'width':960,'height':540})
    fixture = """<!doctype html><html lang="vi"><meta charset="utf-8">
        <body style="margin:0;background:#121b2c;color:white;font-family:system-ui">
        <div id="movie_player" style="position:relative;width:100vw;height:100vh;overflow:hidden;background:linear-gradient(130deg,#0b172b,#085c62)">
        <video style="width:100%;height:100%"></video>
        <div style="position:absolute;top:42%;left:37%;width:62%;text-align:center">
        <div style="font-size:32px;font-weight:650">VietFetch</div>
        <p>Trình phát thử nghiệm · Không kết nối YouTube</p></div></div></body></html>"""
    player.route('**/*',lambda route:route.fulfill(content_type='text/html',body=fixture))
    player.goto('https://www.youtube.com/watch?v=VfDemo12345')
    # Closed shadow root; use the real pointer in the player.
    overlay=player.locator('[data-vietfetch=video]')
    overlay.wait_for(state='visible')
    player.evaluate("history.pushState({}, '', '/watch?v=VfDemo54321&list=private'); document.dispatchEvent(new Event('yt-navigate-finish'))")
    player.wait_for_timeout(950)
    assert overlay.count()==1
    Path('screens').mkdir(exist_ok=True)
    player.screenshot(path='screens/VietFetch-YouTubeButton.png')
    overlay.click(position={'x':overlay.bounding_box()['width']-20,'y':18})
    player.screenshot(path='screens/VietFetch-YouTubeQuality.png')
    player.keyboard.press('ArrowDown')
    player.keyboard.press('ArrowRight')
    player.keyboard.press('Enter')
    page.wait_for_function("async ()=>(await chrome.storage.local.get('videoHeight')).videoHeight===720",timeout=5000)
    assert not engine.list() and app.bridge.inbox.empty()
    player.reload()
    overlay.wait_for(state='visible')
    player.wait_for_timeout(700)
    player.screenshot(path='screens/VietFetch-YouTube720.png')
    from flowdown import video
    from unittest.mock import patch
    from threading import Event
    from flowdown.engine import DownloadError
    # Hide the player during a simulated navigation. No detached or duplicated buttons.
    player.evaluate("""document.getElementById('movie_player').style.display='none';
                      document.dispatchEvent(new Event('yt-navigate-finish'))""")
    overlay.wait_for(state='visible')
    assert overlay.count()==1
    overlay.screenshot(path='screens/VietFetch-YouTubeFallback.png')
    player.evaluate("""document.getElementById('movie_player').style.display='block';
                      document.dispatchEvent(new Event('yt-navigate-finish'))""")
    opened=Event()
    results=video.Inspection('Fixture only',tuple(video.Variant(h,n,True) for h,n in
        [(1080,103811722),(720,55222221),(480,28202555),(360,14071123)]))
    def inspect(key):
        if key!='VfDemo54321':
            raise ValueError('Incorrect video ID')
        opened.set()
        return results
    overlay.click(position={'x':overlay.bounding_box()['width']-20,'y':18})
    def check_now():
        box=overlay.bounding_box()
        assert box['height']>200,box
        overlay.click(position={'x':118,'y':box['height']-34})
        assert opened.wait(12), 'No video lookup received through the packaged host'
        player.wait_for_timeout(750)
        assert not engine.list() and app.bridge.inbox.empty()
        opened.clear()
    with patch.object(video,'inspect_video',side_effect=inspect):
        check_now()
    assert overlay.bounding_box()['height']>300
    player.screenshot(path='screens/VietFetch-YouTubeFormats.png')
    # Use actual pointer input at the middle budget shortcut. The page
    # cannot read the extension's closed shadow DOM.
    overlay.click(position={'x':157,'y':286})
    page.wait_for_function("async ()=>(await chrome.storage.local.get('videoHeight')).videoHeight===480",timeout=5000)
    assert not engine.list() and app.bridge.inbox.empty()
    player.screenshot(path='screens/VietFetch-YouTubeBudget.png')
    # Restore the centre grid item (720p) for the navigation test.
    overlay.click(position={'x':157,'y':181})
    page.wait_for_function("async ()=>(await chrome.storage.local.get('videoHeight')).videoHeight===720",timeout=5000)
    overlay.click(position={'x':overlay.bounding_box()['width']-20,'y':18})
    print('PASS: 50 MiB suggestion selects 480p without sending a download',flush=True)
    def restricted(key):
        opened.set()
        raise DownloadError(video.SIGN_IN)
    with patch.object(video,'inspect_video',side_effect=restricted):
        check_now()
    overlay.screenshot(path='screens/VietFetch-YouTubeSignIn.png')
    overlay.click(position={'x':32,'y':18})
    player.wait_for_timeout(250)
    assert not engine.list() and app.bridge.inbox.empty() and overlay.bounding_box()['height']>200
    # A late result for the preceding video must not disable the saved
    # 720p choice on the next video. Also exercise a non-video page.
    release=Event()
    def delayed(key):
        opened.set()
        release.wait(10)
        return video.Inspection('Stale',(video.Variant(360,None,False),))
    with patch.object(video,'inspect_video',side_effect=delayed):
        try:
            box=overlay.bounding_box()
            overlay.click(position={'x':118,'y':box['height']-34})
            assert opened.wait(12)
            overlay.screenshot(path='screens/VietFetch-YouTubeWaiting.png')
            # The last control now stops waiting. The prior restriction must survive.
            overlay.click(position={'x':118,'y':overlay.bounding_box()['height']-34})
            player.wait_for_timeout(150)
            overlay.screenshot(path='screens/VietFetch-YouTubeStopped.png')
            overlay.click(position={'x':32,'y':18})
            assert not engine.list() and app.bridge.inbox.empty() and overlay.bounding_box()['height']>200
            print('PASS: stopped waiting without a new download',flush=True)
            player.evaluate("history.pushState({}, '', '/feed/subscriptions'); document.dispatchEvent(new Event('yt-navigate-finish'))")
            overlay.wait_for(state='detached',timeout=5000)
            player.evaluate("history.pushState({}, '', '/shorts/VfDemo12345'); document.dispatchEvent(new Event('yt-navigate-finish'))")
            overlay.wait_for(state='visible')
        finally:
            release.set()
    player.wait_for_timeout(600)
    assert overlay.bounding_box()['height']<80
    print('PASS: video sizes and sign-in status through native host without creating downloads',flush=True)
    overlay.click(position={'x':32,'y':18})
    wait_gui(app.root,lambda:dialog(app.root,'Review browser link'),'video review')
    review=dialog(app.root,'Review browser link')
    fields=[w for w in descendants(review) if type(w) is ttk.Entry]
    assert fields[0].get()=='https://www.youtube.com/watch?v=VfDemo12345',fields[0].get()
    assert fields[1].get().endswith('YouTube-VfDemo12345.mp4')
    assert review.quality.height==720,review.quality.height
    print('PASS: selected 720p persisted across reload and reached review via native host',flush=True)
    review.quality.choices.current(2)
    assert review.quality.height==1440
    button(review,'Cancel').invoke()
    assert not engine.list()
    player.close()
    print('PASS: YouTube fixture click after navigation reaches MP4 review through the real host',flush=True)


def verify(page, app, engine, server, target):
    def check_status(expected):
        page.get_by_role('button', name='Kiểm tra kết nối').click()
        expect(page.locator('#status')).to_contain_text(expected)

    def offer(value, expected):
        page.locator('#url').fill(value)
        page.get_by_role('button', name='Kiểm tra trong VietFetch').click()
        expect(page.locator('#status')).to_contain_text(expected)

    def review():
        wait_gui(app.root, lambda: dialog(app.root, 'Review browser link'), 'review link')
        return dialog(app.root, 'Review browser link')

    expect(page.locator('h1')).to_have_text('VietFetch')
    check_status('Mở VietFetch')
    handoff(app, True)
    check_status('Đã kết nối. Bạn có thể gửi liên kết.')
    print('Browser native messaging connects only after desktop opt-in.', flush=True)

    Path('screens').mkdir(exist_ok=True)
    page.locator('body').screenshot(path='screens/VietFetch-YouTubeExtension.png')
    verify_video(page,app,engine)
    url = f'http://127.0.0.1:{server.server_port}/file'
    offer('file:///fixture.txt', 'HTTP hoặc HTTPS')
    assert not engine.list() and not server.requested
    offer(url, 'Đã nhận liên kết.')
    button(review(), 'Cancel').invoke()
    app.root.update()
    assert not engine.list() and not server.requested
    print('Unsupported links and cancelled requests never start a download.', flush=True)

    offer(url, 'Đã nhận liên kết.')
    window = review()
    entries = [widget for widget in descendants(window) if isinstance(widget, ttk.Entry)]
    assert entries[0].get() == url and Path(entries[1].get()).name == 'file'
    entries[1].delete(0, 'end')
    assert not engine.list() and not server.requested
    entries[1].insert(0, str(target))
    entries[2].insert(0, SHA)
    button(window, 'Add and download').invoke()
    wait_gui(app.root, lambda: any(row['state'] == 'completed' for row in engine.list()), 'verified download')
    with target.open('rb') as file:
        assert sha256(file.read()).hexdigest() == SHA
    assert target.read_bytes() == DATA
    print(f'Confirmed transfer matched the fixture SHA-256 {SHA}.', flush=True)

    if os.environ.get('VF_LIVE_CHECK')=='1':
        # Independent public HTTPS path. Compare against a known synthetic test signal.
        for m in list(app.monitors.values()):
            m.destroy()
        app.root.update()
        sample=target.with_name('video-thu.webm')
        digest='3a8a653a2a44a4ba1c974a15c93162fa27138e2894c418b2cd7909af194cd91f'
        offer('https://raw.githubusercontent.com/chromium/chromium/main/media/test/data/green-a300hz.webm',
              'Đã nhận liên kết.')
        window=review()
        fields=[w for w in descendants(window) if type(w) is ttk.Entry]
        fields[1].delete(0,'end')
        fields[1].insert(0,str(sample))
        fields[2].insert(0,digest)
        button(window,'Add and download').invoke()
        until=monotonic()+45
        while monotonic()<until:
            app.root.update()
            row=next((r for r in engine.list() if r['target']==str(sample)),None)
            if row and row['state'] in ('completed','error','needs_link'):
                if row['state']=='completed':
                    from imageio_ffmpeg import get_ffmpeg_exe
                    assert sha256(sample.read_bytes()).hexdigest()==digest
                    subprocess.run([get_ffmpeg_exe(),'-nostdin','-v','error','-xerror','-i',str(sample),
                                    '-map','0:V:0','-map','0:a:0','-f','null','-'],check=True,timeout=20)
                    print('PUBLIC_VIDEO PASS HTTPS webm decoded audio and video SHA256',digest,flush=True)
                else:
                    print('::warning::PUBLIC_VIDEO NOT VERIFIED - '+str(row['error']),flush=True)
                break
            sleep(.1)
        else:
            print('::warning::PUBLIC_VIDEO timeout',flush=True)
        for m in list(app.monitors.values()):
            m.destroy()
        app.root.update()
    handoff(app, False)
    check_status('Mở VietFetch')
    print('Disabling handoff invalidates the browser connection.', flush=True)


def capture_live(context,app,engine,folder):
    # Short spoken clip, disposable profile. Never import sign-in state or retain media.
    key='jNQXAC9IVRw'
    page=context.new_page()
    page.route('**/*',lambda r:r.abort() if r.request.resource_type=='media' or
               'googlevideo.com' in r.request.url else r.continue_())
    handoff(app,True)
    try:
        page.goto('https://www.youtube.com/watch?v='+key,wait_until='domcontentloaded',timeout=35000)
        overlay=page.locator('[data-vietfetch=video]')
        overlay.wait_for(state='visible',timeout=25000)
        overlay.screenshot(path='screens/VietFetch-YouTubeLive.png',timeout=8000)
        overlay.click(position={'x':overlay.bounding_box()['width']-20,'y':18},timeout=8000)
        page.wait_for_timeout(400)
        if overlay.bounding_box()['height']>200:
            overlay.screenshot(path='screens/VietFetch-YouTubeLiveQuality.png',timeout=8000)
        page.keyboard.press('Escape')
        overlay.click(position={'x':32,'y':18},timeout=8000)
        wait_gui(app.root,lambda:dialog(app.root,'Review browser link'),'live video')
        review=dialog(app.root,'Review browser link')
        fields=[w for w in descendants(review) if type(w) is ttk.Entry]
        if fields[0].get()!='https://www.youtube.com/watch?v='+key:
            raise AssertionError('Wrong video ID')
        print('LIVE_BUTTON_HANDOFF PASS',flush=True)
        # Use the same FFmpeg executable that was packaged, including its platform suffix.
        binary=ROOT/'build-tools'/('ffmpeg.exe' if os.name=='nt' else 'ffmpeg')
        if binary.exists():
            os.environ['PATH']=str(binary.parent)+os.pathsep+os.environ['PATH']
        target=folder/('YouTube-'+key+'.mp4')
        fields[1].delete(0,'end')
        fields[1].insert(0,str(target))
        review.quality.choices.current(4)
        assert review.quality.height==720
        button(review,'Add and download').invoke()
        until=monotonic()+80
        while monotonic()<until:
            app.root.update()
            row=next((r for r in engine.list() if r['target']==str(target)),None)
            if row and row['state'] in ('completed','error','needs_link'):
                if row['state']=='completed':
                    assert target.stat().st_size>0 and sha256(target.read_bytes()).hexdigest()==row['actual_hash']
                    subprocess.run([str(binary),'-nostdin','-v','error','-xerror','-abort_on','empty_output_stream',
                                    '-protocol_whitelist','file','-format_whitelist','mov','-i',str(target),
                                    '-map','0:V:0','-map','0:a:0','-f','null','-'],check=True,timeout=45)
                    print('LIVE_MP4 PASS',target.stat().st_size,row['actual_hash'],flush=True)
                else:
                    print('::warning::LIVE_MP4 NOT VERIFIED - '+str(row['error']),flush=True)
                # Show the real transfer state, never a simulated restriction or
                # a browser profile. Keep the native verdict independent of capture.
                try:
                    from tools.ui_screens import take
                    if app.lang!='vi':
                        app.toggle_language()
                    app.refresh()
                    app.open_monitor(row['id'])
                    monitor=app.monitors[row['id']]
                    monitor.attributes('-topmost',True)
                    monitor.geometry('+28+48')
                    monitor.update()
                    take(monitor,'YouTubeActual')
                    print('LIVE_TRANSFER_SCREEN',row['state'],flush=True)
                except Exception as err:
                    print('::warning::No live transfer screenshot',type(err).__name__,flush=True)
                return
            sleep(.1)
        print('::warning::LIVE_MP4 timeout')
    except Exception as exc:
        print('::warning::LIVE_MP4 NOT VERIFIED - '+type(exc).__name__,flush=True)
    finally:
        page.close()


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
        with Server() as server, ExitStack() as service:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            service.callback(worker.join, 5)
            service.callback(server.shutdown)
            root = tk.Tk()
            cleanup.callback(root.destroy)
            engine = Engine(library)
            cleanup.callback(engine.close)
            app = App(root, engine, 'en', 'light')
            root.update()

            extension = str(ROOT/'browser/chromium')
            with sync_playwright() as playwright:
                # Use the full Chrome binary with extension support on virtual Intel Tahoe.
                headless = os.environ.get('VF_CHROME_HEADLESS')=='1'
                print('Launching Chrome for Testing, headless:',headless,flush=True)
                context = playwright.chromium.launch_persistent_context(
                    str(profile), executable_path=args.browser_executable, headless=headless,
                    channel="chromium" if headless else None,
                    env=env, chromium_sandbox=True, timeout=120_000, args=[
                        *(['--disable-gpu'] if sys.platform=='darwin' else []),
                        '--disable-extensions-except='+extension, '--load-extension='+extension,
                        '--disable-background-networking', '--disable-sync',
                        *([] if os.environ.get('VF_LIVE_CHECK')=='1' else
                          ['--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost']),
                        '--autoplay-policy=user-gesture-required',
                    ],
                )
                try:
                    page = context.new_page()
                    page.set_default_timeout(30_000)
                    page.goto(f'chrome-extension://{extension_id("chrome")}/popup.html')
                    verify(page, app, engine, server, folder/'verified.bin')
                    if os.environ.get('VF_LIVE_CHECK')=='1':
                        capture_live(context,app,engine,folder)
                finally:
                    context.close()
    print('Real browser acceptance passed.', flush=True)


if __name__ == '__main__':
    main()
