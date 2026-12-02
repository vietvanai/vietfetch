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
    browser = 'firefox' if args.firefox else 'chrome' if args.host else 'chromium'
    cmd = ([str(args.host.resolve()), '--register-browser', browser] if args.host
           else [sys.executable, str(ROOT/'tools/register_browser.py'), browser])

    def run_registration(*flags):
        subprocess.run(cmd + list(flags), env=env, timeout=20, check=True, stdout=subprocess.DEVNULL)

    run_registration('--apply')
    cleanup.callback(run_registration, '--remove', '--apply')
    manifest, registry = location(browser, home=home, data=library, config=config)
    profile = tmp/'profile'
    if not registry and not args.firefox:
        profile_hosts = profile/'NativeMessagingHosts'
        profile_hosts.mkdir(parents=True)
        shutil.copyfile(manifest, profile_hosts/(HOST+'.json'))
    return env, library, profile


class ChromePopup:
    def __init__(self, page):
        self.page = page

    def expect_title(self):
        from playwright.sync_api import expect
        expect(self.page.locator('h1')).to_have_text('VietFetch')

    def click(self, button_id, expected, url=None):
        from playwright.sync_api import expect
        if url is not None:
            self.page.locator('#url').fill(url)
        self.page.locator('#' + button_id).click()
        expect(self.page.locator('#status')).to_contain_text(expected)


class FirefoxPopup:
    def __init__(self, driver):
        self.driver = driver

    def expect_title(self):
        from selenium.webdriver.common.by import By
        assert self.driver.find_element(By.TAG_NAME, 'h1').text == 'VietFetch'

    def click(self, button_id, expected, url=None):
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support import expected_conditions as condition
        from selenium.webdriver.support.wait import WebDriverWait

        if url is not None:
            field = self.driver.find_element(By.ID, 'url')
            field.clear()
            field.send_keys(url)
        self.driver.find_element(By.ID, button_id).click()
        WebDriverWait(self.driver, 12).until(
            condition.text_to_be_present_in_element((By.ID, 'status'), expected),
            message=f'Expected {expected!r}; status was {self.driver.find_element(By.ID, "status").text!r}',
        )


def verify(popup, app, engine, server, target):
    def review():
        wait_gui(app.root, lambda: dialog(app.root, 'Review browser link'), 'review link')
        return dialog(app.root, 'Review browser link')

    popup.expect_title()
    popup.click('check', 'Open VietFetch')
    handoff(app, True)
    popup.click('check', 'Connected. You can send a link.')
    print('Browser native messaging connects only after desktop opt-in.', flush=True)

    url = f'http://127.0.0.1:{server.server_port}/file'
    popup.click('send', 'direct HTTP(S)', 'file:///fixture.txt')
    assert not engine.list() and not server.requested
    popup.click('send', 'Link received.', url)
    button(review(), 'Cancel').invoke()
    app.root.update()
    assert not engine.list() and not server.requested
    print('Unsupported links and cancelled requests never start a download.', flush=True)

    popup.click('send', 'Link received.', url)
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
    popup.click('check', 'Open VietFetch')
    print('Disabling handoff invalidates the browser connection.', flush=True)


def firefox_popup(folder, env, cleanup):
    import json

    from selenium.webdriver import Firefox, FirefoxOptions
    from selenium.webdriver.firefox.service import Service
    from selenium.webdriver.support.wait import WebDriverWait

    fixture = folder/'firefox-addon'
    shutil.copytree(ROOT/'browser/firefox', fixture)
    # Have the temporary extension open its own popup in a tab. Firefox
    # restricts WebDriver navigation directly to an extension origin.
    (fixture/'qa-open-popup.js').write_text(
        "browser.runtime.onInstalled.addListener(() => browser.tabs.create({"
        "url: browser.runtime.getURL('popup.html')}));",
        encoding='utf-8',
    )
    manifest_path = fixture/'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['background']['scripts'].append('qa-open-popup.js')
    manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
    archive = Path(shutil.make_archive(str(folder/'vietfetch-firefox'), 'zip', fixture))
    extension = archive.rename(archive.with_suffix('.xpi'))
    options = FirefoxOptions()
    options.add_argument('-headless')
    # Firefox treats extension pages as privileged browser UI. The driver is
    # bound to the disposable runner and opened only with this fixture.
    driver = Firefox(options=options, service=Service(service_args=['--allow-system-access'], env=env))
    cleanup.callback(driver.quit)
    original_tabs = set(driver.window_handles)
    assert driver.install_addon(str(extension), temporary=True) == extension_id('firefox')
    popup_tabs = WebDriverWait(driver, 12).until(
        lambda browser: set(browser.window_handles) - original_tabs,
        message='Firefox extension did not open its QA popup tab.',
    )
    driver.switch_to.window(popup_tabs.pop())
    return FirefoxPopup(driver)


def chrome_popup(profile, env, executable, cleanup):
    from playwright.sync_api import sync_playwright

    extension = str(ROOT/'browser/chromium')
    playwright = cleanup.enter_context(sync_playwright())
    context = playwright.chromium.launch_persistent_context(
        str(profile), executable_path=executable, headless=False,
        env=env, chromium_sandbox=True, timeout=30_000, args=[
            '--disable-extensions-except='+extension, '--load-extension='+extension,
            '--disable-background-networking', '--disable-sync',
            '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost',
        ],
    )
    cleanup.callback(context.close)
    page = context.new_page()
    page.set_default_timeout(12_000)
    page.goto(f'chrome-extension://{extension_id("chrome")}/popup.html')
    return ChromePopup(page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', type=Path, help='Built VietFetch console host')
    parser.add_argument('--browser-executable', type=Path, help='Override Playwright Chrome for Testing')
    parser.add_argument('--firefox', action='store_true', help='Test the Firefox extension using Selenium')
    args = parser.parse_args()
    if args.firefox and os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
        parser.error('Firefox extension UI automation requires a disposable hosted runner.')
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
        engine = Engine(library)
        cleanup.callback(engine.close)
        root = tk.Tk()
        cleanup.callback(root.destroy)
        app = App(root, engine, 'en', 'light')
        root.update()

        popup = (firefox_popup(folder, env, cleanup) if args.firefox
                 else chrome_popup(profile, env, args.browser_executable, cleanup))
        verify(popup, app, engine, server, folder/'verified.bin')
    print('Real browser acceptance passed.', flush=True)


if __name__ == '__main__':
    main()
