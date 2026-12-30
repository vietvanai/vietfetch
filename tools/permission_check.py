"""Drive the real Chrome permission dialog only on a disposable CI display."""
import csv
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import ExitStack
from playwright.sync_api import expect, sync_playwright
from browser_check import BrowserBridge, DATA, FixtureServer, Handler, ROOT, wait_for
from tools.register_browser import extension_id


def respond(folder, grant, match='download'):
    # Only interact with the native Chrome prompt shown by our own test extension.
    image = folder/'dialog.png'
    time.sleep(2)
    subprocess.run(['scrot', '-o', str(image)], check=True)
    output = subprocess.check_output(['tesseract', str(image), 'stdout', '--psm', '11', 'tsv'], text=True)
    words = list(csv.DictReader(io.StringIO(output), delimiter='\t', quoting=csv.QUOTE_NONE))
    labels = ' '.join(w['text'] for w in words if w['text'])
    print('Dialog:', labels[:500])
    assert match in labels.lower() and 'VietFetch' in labels
    if not grant:
        subprocess.run(['xdotool','key','Escape'], check=True)
        return
    button = next(w for w in words if w['text'].lower() == 'allow')
    x = int(button['left']) + int(button['width'])//2
    y = int(button['top']) + int(button['height'])//2
    subprocess.run(['xdotool','mousemove',str(x),str(y),'click','1'], check=True)


def check_media(ctx, popup, tmp, bridge, port):
    # Only allow the disposable loopback fixture. Leave the extension unmodified.
    base=f'http://127.0.0.1:{port}'
    view=ctx.new_page()
    out=Path('media-screens')
    out.mkdir(exist_ok=True)
    def route(r):
        tag='audio' if r.request.url.endswith('/sound') else 'video'
        src='mau.wav' if tag=='audio' else 'mau.webm'
        page=f"""<!doctype html><html lang="vi"><meta charset="utf-8">
        <style>body{{background:#f0f5f6;color:#153344;margin:34px 50px;font:15px system-ui}}
        h1{{font-size:24px;line-height:1.3;margin:7px 0 20px}}small{{color:#007469;font-weight:700}}
        section{{position:relative;background:linear-gradient(125deg,#203147,#03685c);height:332px;border-radius:14px;color:white}}
        video{{width:100%;height:100%;display:block}} audio{{width:88%;margin:196px 6% 0}}
        section span{{position:absolute;top:27%;left:0;width:100%;text-align:center;font-size:22px}}</style>
        <small>VIETFETCH &nbsp; / &nbsp; TRANG KIỂM THỬ CỤC BỘ</small><h1>Nguồn {'âm thanh' if tag=='audio' else 'video'} trực tiếp</h1>
        <section><{tag} src="/{src}" controls preload="none"></{tag}><span>{src}</span></section></html>"""
        r.fulfill(content_type='text/html',body=page)
    view.route(base+'/media/*',route)
    view.goto(base+'/media/movie')
    overlay=view.locator('[data-vietfetch=media]')
    assert overlay.count()==0
    popup.bring_to_front()
    popup.evaluate("""() => {
        chrome.permissions.request({origins:['http://127.0.0.1/*']}, ok=>window.granted=ok);
    }""")
    respond(tmp,True,'127')
    popup.wait_for_function('window.granted === true')
    popup.wait_for_function("async () => (await chrome.scripting.getRegisteredContentScripts()).some(s=>s.id==='vf-approved-media')")
    view.bring_to_front()
    view.set_viewport_size(dict(width=800,height=490))
    for name, path, src in [('Video','movie','mau.webm'),('Audio','sound','mau.wav')]:
        view.goto(base+'/media/'+path)
        overlay.wait_for(state='visible',timeout=8000)
        view.screenshot(path=out/f'VietFetch-{name}.png')
        overlay.click()
        assert wait_for(bridge.take,'No direct media request',8)==base+'/'+src
    popup.reload()
    site=popup.locator('#media-site')
    expect(site).to_contain_text('Tắt nút tải')
    expect(popup.locator('#detected option')).to_have_count(1)
    expect(popup.locator('#detected option')).to_contain_text('mau.wav')
    popup.bring_to_front()
    popup.locator('#check').click()
    expect(popup.locator('#status')).to_contain_text('Đã kết nối')
    popup.locator('body').screenshot(path=out/'VietFetch-MediaSite.png')
    site.click()
    expect(site).to_contain_text('Bật nút tải')
    popup.wait_for_function("async () => !(await chrome.scripting.getRegisteredContentScripts()).some(s=>s.id==='vf-approved-media')")
    view.bring_to_front()
    view.reload()
    view.wait_for_timeout(1250)
    assert overlay.count()==0
    view.close()
    print('PASS: opt-in, direct video and audio handoff, discovery and revocation')


def run(tmp, stack):
    home = tmp/'home'
    downloads = home/'Downloads'
    downloads.mkdir(parents=True)
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home/'.config'),
               XDG_DATA_HOME=str(home/'.local/share'))
    subprocess.run([sys.executable, str(ROOT/'tools/register_browser.py'), 'chromium', '--apply'],
                   env=env, check=True)
    state = home/'.local/share/FlowDown'
    bridge = BrowserBridge(state)
    stack.callback(bridge.close)
    server = stack.enter_context(FixtureServer(('127.0.0.1',0), Handler))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stack.callback(server.shutdown)
    extension = str(ROOT/'browser/chromium')
    profile = home/'.config/chromium'
    pw = stack.enter_context(sync_playwright())
    ctx = pw.chromium.launch_persistent_context(str(profile), headless=False,
        executable_path=pw.chromium.executable_path, env=env, chromium_sandbox=True,
        args=['--lang=en-US','--disable-extensions-except='+extension,'--load-extension='+extension,
              '--no-first-run','--no-default-browser-check','--disable-background-networking'])
    stack.callback(ctx.close)
    popup = ctx.new_page()
    ctx.new_cdp_session(popup).send('Browser.setDownloadBehavior', {'behavior':'default'})
    popup.goto(f'chrome-extension://{extension_id("chrome")}/popup.html')
    print(popup.evaluate('navigator.userAgent'))
    box = popup.locator('#capture')
    note = popup.locator('#capture-state')

    def check(enabled):
        expect(box).to_be_enabled()
        expect(box).to_be_checked(checked=enabled)
        assert popup.evaluate("chrome.permissions.contains({permissions:['downloads']})") == enabled

    def download(name, capture):
        tab = ctx.new_page()
        tab.goto(f'http://127.0.0.1:{server.server_port}/page/{name}', wait_until='commit')
        if capture:
            item = wait_for(bridge.take, 'No capture with permission enabled', 12)
            assert item.url.endswith('/'+name)
            popup.bring_to_front()
            box.click()
            expect(note).to_contain_text('đang chờ')
            check(True)
            item.decline()
        output = downloads/f'vietfetch-{name}.bin'
        wait_for(output.is_file, 'Missing browser file', 15)
        assert output.read_bytes() == DATA and bridge.take() is None
        output.unlink()
        tab.close()
        print('Verified', name, 'captured' if capture else 'browser only')

    check(False)
    for grant in (False, True):
        popup.bring_to_front()
        box.click()
        respond(tmp, grant)
        check(grant)
        if not grant:
            expect(note).to_contain_text('Chưa được cấp quyền')
            download('decline', False)
    popup.reload()
    check(True)
    def exclusions(domain, suffix):
        popup.bring_to_front()
        popup.locator('.exceptions summary').click()
        popup.locator('#domains').fill(domain)
        popup.locator('#extensions').fill(suffix)
        popup.locator('#rules button').click()
        expect(popup.locator('#rules-status')).to_contain_text('Đã lưu')
        popup.reload()
        check(True)
        expect(popup.locator('#domains')).to_have_value(domain)
        expect(popup.locator('#extensions')).to_have_value(suffix)

    exclusions('127.0.0.1', '')
    download('decline', False)
    exclusions('', 'bin')
    download('manual', False)
    exclusions('example.org', 'pdf')
    download('accept', True)
    exclusions('', '')
    box.click()
    check(False)
    popup.reload()
    check(False)
    download('manual', False)
    print('PASS: deny, grant, persistence, busy guard, removal and fallback')
    check_media(ctx,popup,tmp,bridge,server.server_port)


if __name__ == '__main__':
    if os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or not os.environ.get('DISPLAY'):
        raise SystemExit('Requires a disposable hosted runner and Xvfb')
    with tempfile.TemporaryDirectory() as directory, ExitStack() as cleanup:
        run(Path(directory), cleanup)
