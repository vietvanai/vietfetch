"""Real downloads on Linux (Xvfb) and disposable GitHub-hosted macOS runners."""
import argparse
from contextlib import ExitStack
import socketserver
import json
import os
import platform
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from flowdown.browser_bridge import BrowserBridge, Capture, HOST
from flowdown.engine import Engine
from tools.register_browser import location, manifest

INTEL_TAHOE = (sys.platform=='darwin' and platform.machine()=='x86_64'
               and platform.mac_ver()[0].startswith('26.') and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted')


def diagnose(kind, binary):
    # Report only test-app liveness and OS fault counts on the disposable runner.
    reports = Path.home()/'Library/Logs/DiagnosticReports'
    print('IconServices crash reports:',len(list(reports.glob('iconservicesagent*.ips'))))
    subprocess.run(['screencapture','-x',f'screens/{kind}-failure.png'],timeout=10)
    proc = subprocess.run(['./mac_prompt','pid',binary],capture_output=True,text=True,timeout=10)
    pid = proc.stdout.strip()
    if not pid.isdigit() or proc.returncode:
        return
    with tempfile.TemporaryDirectory() as folder:
        trace = Path(folder)/'sample.txt'
        subprocess.run(['sample',pid,'1','10','-file',str(trace)],timeout=15)
        if trace.is_file():
            lines = trace.read_text(errors='replace').splitlines()
            print('Main thread sample:', [line.strip()[:170] for line in lines
                  if any(k in line.lower() for k in ('iconservices','iconforfile','xpc_connection_send_message_with_reply_sync','nsalert'))][:8])


DATA = bytes(range(256)) * 16384


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/restart-edge':
            # Start a page download independently of extension lifecycle events.
            body = b'''<!doctype html><title>VietFetch</title>
                <a href="/accept" id="file">VietFetch download test</a>
                <script>setTimeout(() => document.getElementById("file").click(), 6000)</script>'''
            self.send_response(200)
            self.send_header('Content-Type','text/html')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == '/phase':
            body = b'restart' if self.server.restarted else b'initial'
            self.send_response(200)
            self.send_header('Cache-Control','no-store')
            self.send_header('Access-Control-Allow-Origin','*')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == '/manual-ready':
            ready = self.server.manual_ready.wait(45)
            self.send_response(204 if ready else 408)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            return
        if self.path.startswith('/result/'):
            self.server.results.add(self.path)
            self.send_response(204)
            self.send_header('Access-Control-Allow-Origin','*')
            self.end_headers()
            return
        if self.path in ('/page/accept', '/page/decline', '/page/manual'):
            body = ('<html><body><a id="link" href="'+self.path[5:]+'">Download</a>'
                    '<script>document.getElementById("link").click()</script></body></html>').encode()
            self.send_response(200)
            self.send_header('Content-Type','text/html')
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path not in ('/accept', '/decline', '/manual'):
            self.send_error(404)
            return
        start, end = 0, len(DATA)-1
        if self.headers.get('Range'):
            first, last = self.headers['Range'].removeprefix('bytes=').split('-')
            start = int(first)
            end = int(last) if last else end
            self.send_response(206)
            self.send_header('Content-Range', f'bytes {start}-{end}/{len(DATA)}')
        else:
            self.send_response(200)
        self.send_header('ETag','"fixture-1"')
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Disposition', 'attachment; filename="vietfetch-%s.bin"' % self.path[1:])
        self.send_header('Content-Length', str(end-start+1))
        self.end_headers()
        try:
            for i in range(start, end+1, 32768):
                self.wfile.write(DATA[i:min(i+32768,end+1)])
                # Leave time for first-run download checks on a loaded Mac.
                # Keep sending data even if the extension never sees the transfer.
                time.sleep(.15 if sys.platform == 'darwin' and not self.headers.get('Range') else .025)
        except (BrokenPipeError, ConnectionResetError):
            pass


def wait_for(check, message, duration=30):
    end = time.monotonic() + duration
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(.1)
    raise AssertionError(message)


class FixtureServer(ThreadingHTTPServer):
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def confirm_in_app(engine, item, target, kind):
    """Exercise the actual desktop confirmation for a local fixture only."""
    import tkinter as tk
    from tkinter import ttk
    from flowdown.app import App
    from tools.ui_screens import take

    def controls(widget):
        for child in widget.winfo_children():
            yield child
            yield from controls(child)

    root = tk.Tk()
    try:
        root.geometry('1000x650+5+28')
        app = App(root, engine, 'vi', 'light')
        root.geometry('1000x650+5+28')
        root.update()
        app.add_dialog(initial_url=item.url, capture=item)
        dialog = next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))
        dialog.attributes('-topmost', True)
        dialog.update()
        entries = [w for w in controls(dialog) if type(w) is ttk.Entry]
        assert len(entries) == 5
        assert Path(entries[1].get()).name == item.name or not item.name
        assert entries[0].instate(['readonly']) and entries[0].get() == item.url
        button = next(w for w in controls(dialog) if isinstance(w,ttk.Button)
                      and w.cget('text') == app.t('start'))
        assert button.winfo_ismapped() and button.winfo_rooty()+button.winfo_height() <= dialog.winfo_rooty()+dialog.winfo_height()
        Path('screens').mkdir(exist_ok=True)
        take(dialog, kind.title()+'-Review')
        entries[1].delete(0,'end')
        entries[1].insert(0,str(target))
        button.invoke()
        assert item.accepted and item.done.is_set()
    finally:
        root.destroy()


def first_permission(kind, server):
    """Use the real browser prompt, never a pre-authorized profile."""
    Path('screens').mkdir(exist_ok=True)
    def shot(label):
        path = f'screens/{kind}-{label}.png'
        time.sleep(1)
        subprocess.run(['screencapture','-x',path],check=True)
        return path
    def act(step, label):
        for _ in range(3):
            if subprocess.run(['./mac_prompt',step,shot(label)]).returncode == 0:
                return
        raise AssertionError('Expected VietFetch browser UI not found: '+step)
    try:
        wait_for(lambda:'/result/new-profile' in server.results,'No fresh permission state',25)
    except AssertionError:
        shot('startup-error')
        raise
    act('toggle','setup')
    try:
        wait_for(lambda:'/result/toggled' in server.results,'Space did not activate switch',4)
    except AssertionError:
        # A focused checkbox in a newly opened macOS popup may miss Space.
        # Use the actual control center, never fixed desktop coordinates.
        point = wait_for(lambda:next((r for r in server.results if r.startswith('/result/switch-')),None),
                         'Cannot locate the capture switch',5)
        x,y = point.split('-')[1:]
        assert x.isdigit() and y.isdigit()
        if '/result/toggled' not in server.results:
            act('click-switch-'+x+'-'+y, 'switch-retry')
        wait_for(lambda:'/result/toggled' in server.results,'Switch did not receive a user gesture',250 if INTEL_TAHOE else 8)
    act('allow','permission')
    try:
        wait_for(lambda:'/result/persisted' in server.results,'Prompt still visible',10)
    except AssertionError:
        # Only retry after rechecking the visible permission text and active browser.
        result = subprocess.run(['./mac_prompt','allow',shot('permission-recheck')])
        print('Prompt recheck:',result.returncode)
        wait_for(lambda:'/result/persisted' in server.results,'Missing downloads permission after reload',250 if INTEL_TAHOE else 20)
    shot('enabled')
    print('Permission granted and verified after page reload')


def run(kind, binary, tmp, packaged, cleanup):
    # Isolate the OS registration, browser profile and download directory.
    home = tmp/'home'
    (home/'Downloads').mkdir(parents=True)
    config = home/'.config'
    data = home/'.local/share'
    state = data/'FlowDown'
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(config), XDG_DATA_HOME=str(data))
    mac = sys.platform == 'darwin'
    if mac:
        if not packaged or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
            raise RuntimeError('Requires a disposable macOS runner with a built host')
        from flowdown.storage import app_data
        state = app_data()
        if state.exists():
            raise RuntimeError('Test requires an empty runner library')
        env = os.environ.copy()
    server = FixtureServer(('127.0.0.1',0), Handler)
    server.results = set()
    server.manual_ready = threading.Event()
    server.restarted = False
    first = mac and os.environ.get('VF_FIRST_PERMISSION') == '1'
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}'
    extension = tmp/'extension'
    firefox = kind == 'firefox'
    shutil.copytree(ROOT/'browser'/('firefox' if firefox else 'chromium'),extension)
    # Pre-grant downloads in this test copy only. No changes to shipping permissions.
    metadata = extension/'manifest.json'
    m = json.loads(metadata.read_text())
    if not first:
        m['permissions'].extend(m.pop('optional_permissions'))
        metadata.write_text(json.dumps(m))
    else:
        assert 'downloads' not in m['permissions'] and 'downloads' in m['optional_permissions']
        assert '<html' not in (extension/'popup.css').read_text().lower()
        with (extension/'popup.js').open('a') as popup:
            popup.write('''
;(() => {
  const box = document.querySelector('#capture');
  const ready = setInterval(() => {
    if (box.disabled) return;
    clearInterval(ready);
    chrome.permissions.contains({permissions:['downloads']}, ok => {
      if (location.hash === '#restart') {
        if (ok && box.checked) {
          document.getElementById('check').click();
          chrome.runtime.sendMessage({test:'restart-ui'});
        }
        return;
      }
      if (!ok && !box.checked && !location.hash) {
        box.focus();
        box.addEventListener('change', event => {
          if (event.isTrusted && box.checked) chrome.runtime.sendMessage({test:'toggled'});
        }, {once:true});
        const rect = box.getBoundingClientRect();
        const dx = window.mozInnerScreenX ?? (screenX+(outerWidth-innerWidth)/2);
        const dy = window.mozInnerScreenY ?? (screenY+outerHeight-innerHeight);
        chrome.runtime.sendMessage({test:'switch',x:Math.round(dx+rect.left+rect.width/2),
                                    y:Math.round(dy+rect.top+rect.height/2)});
        chrome.runtime.sendMessage({test:'fresh'});
        chrome.permissions.onAdded.addListener(change => {
          if (change.permissions.includes('downloads')) {
            location.hash='approved';
            setTimeout(() => location.reload(),500);
          }
        });
      } else if (ok && box.checked && location.hash === '#approved') {
        chrome.runtime.sendMessage({test:'persisted'});
      }
    });
  },100);
})();
''')
    with (extension/'background.js').open('a') as out:
        out.write("""
;(() => {
  const base = %s, first = %s, edgeRestart = %s;
  const started = new Set();
  function download(key) {
    if (started.has(key)) return;
    started.add(key);
    chrome.tabs.create({url:base+'/page/'+key});
  }
  let manualStarted = false, shown = false;
  function showState() {
    if (!first || shown) return;
    shown = true;
    chrome.windows.create({url:chrome.runtime.getURL('popup.html#restart'),type:'popup',
                           width:420,height:640,focused:true});
  }
  // A tab navigation can be throttled while the desktop confirmation is frontmost.
  const report = label => fetch(base+'/result/'+label, {cache:'no-store'})
    .catch(() => chrome.tabs.create({url:base+'/result/'+label,active:false}));
  function verifyFinal(id, key) {
    let remaining = 60;
    function sample() {
      chrome.downloads.search({id}, rows => {
        const row = rows?.[0];
        if (!row || !row.url.startsWith(base+'/')) return;
        if (row.state === 'interrupted' && row.error === 'USER_CANCELED' &&
            (!row.paused || !row.canResume)) return report(key+'-cancelled');
        if (row.state === 'complete') return report(key+'-complete');
        if (--remaining > 0) setTimeout(sample, 500);
        else report(key+'-timeout-'+row.state+'-'+row.paused+'-'+row.canResume);
      });
    }
    sample();
  }
  function observe() {
  chrome.downloads.onCreated.addListener(row => {
    if (row.url?.startsWith(base+'/')) {
      const key = row.url.slice(base.length+1);
      report(key+'-created-'+row.state+'-'+row.bytesReceived);
      verifyFinal(row.id,key);
    }
  });
  chrome.downloads.onChanged.addListener(delta => {
    if (!delta.state && !delta.paused && !delta.error) return;
    chrome.downloads.search({id:delta.id}, rows => {
      const row = rows?.[0];
      if (!row?.url.startsWith(base+'/')) return;
      const key = row.url.slice(base.length+1);
      if (key === 'accept' && row.paused) showState();
      if (key === 'manual' && row.paused && !manualStarted) {
        manualStarted = true;
        fetch(base+'/manual-ready').then(r => {
          if (r.ok) chrome.downloads.cancel(row.id, () => {
            if (chrome.runtime.lastError) return report('manual-cancel-error');
            report('manual-command-complete');
            verifyFinal(row.id,key);
          });
          else report('manual-timeout');
        }).catch(() => report('manual-network-error'));
      }
      const error = row.error || delta.error?.current || 'none';
      report(key+'-'+row.state+'-'+(row.paused?'paused':'active')+'-'+error);
      // Chromium may keep paused=true on terminal cancellation.
      if (row.state === 'interrupted' && error === 'USER_CANCELED' &&
          (!row.paused || !row.canResume)) {
        report(key+'-cancelled');
      }
      if (row.state === 'complete') report(key+'-complete');
    });
  });
  }
  function begin() {
    observe();
    if (edgeRestart) {
      chrome.downloads.search({state:'in_progress'}, rows => {
        if (rows?.some(row => row.url === base+'/accept' && row.paused)) showState();
      });
    }
    if (!edgeRestart) download('accept');
    download('decline');
    download('manual');
  }
  chrome.runtime.onMessage.addListener((message, sender) => {
    if (!first || sender.id !== chrome.runtime.id) return;
    if (message.test === 'restart-ui') report('restart-ui');
    if (message.test === 'fresh') report('new-profile');
    if (message.test === 'switch') report('switch-'+message.x+'-'+message.y);
    if (message.test === 'toggled') report('toggled');
    if (message.test === 'persisted') {
      report('persisted');
      if (recovering) begin();
    }
  });
  let starting = false, recovering = false;
  function start() {
    if (starting) return;
    starting = true;
    report('installed');
    chrome.runtime.sendNativeMessage('com.vietfetch.handoff', {v:1,action:'ping'}, reply => {
      const error = chrome.runtime.lastError;
      if (error) return report('ping-error');
      report('ping-'+reply.code);
      if (reply.code !== 'ready') return;
      if (!first) return begin();
      fetch(base+'/phase').then(r => r.text()).then(phase => {
        chrome.permissions.contains({permissions:['downloads']}, ok => {
          if (chrome.runtime.lastError) return report('permission-error');
          if (phase === 'restart') {
            report(ok ? 'retained' : 'lost');
            if (ok) return begin();
            recovering = true;
          } else if (ok) return report('unexpected-pregrant');
          chrome.windows.create({url:chrome.runtime.getURL('popup.html'),type:'popup',
                                 width:420,height:640,focused:true});
        });
      }).catch(() => report('phase-error'));
    });
  }
  if (typeof browser !== 'undefined' && chrome.runtime.getManifest().manifest_version === 2)
    setTimeout(start, 1000);
  else {
    chrome.runtime.onInstalled.addListener(start);
    if (first) chrome.runtime.onStartup.addListener(start);
    // When Edge first starts the worker on a download, the startup event
    // may already have passed. No new listener wakes the worker here.
    if (edgeRestart) setTimeout(start, 900);
  }
})();
""" % (json.dumps(base),json.dumps(first),json.dumps(first and kind == 'edge')))
    if mac:
        cmd = [str(packaged.resolve()), '--register-browser', kind]
        descriptor, _ = location(kind)
        if descriptor.exists():
            raise RuntimeError('Registration already exists')
        subprocess.run(cmd + ['--apply'], check=True)
        cleanup.callback(subprocess.run, cmd + ['--remove', '--apply'], check=True)
    else:
        host = tmp/'native-host'
        import shlex
        host.write_text('#!/bin/sh\nexec '+shlex.join([sys.executable,str(ROOT/'launch_host.py')])+' "$@"\n')
        host.chmod(0o700)
        descriptor, _ = location(kind,platform='linux',home=home,config=config)
        descriptor.parent.mkdir(parents=True, exist_ok=True)
        descriptor.write_text(json.dumps(manifest(kind,host)))
    if firefox:
        if mac and not first:
            env['MOZ_HEADLESS'] = '1'
        command = ['web-ext','run','--firefox',binary,'--source-dir',str(extension),'--no-reload',
                   '--pref=browser.download.useDownloadDir=true','--pref=browser.download.folderList=2',
                   '--pref=browser.download.dir='+str(home/'Downloads'),
                   '--pref=browser.helperApps.neverAsk.saveToDisk=application/octet-stream']
        if first:
            profile = tmp/'firefox-profile'
            profile.mkdir()
            command.extend(['--firefox-profile',str(profile),'--keep-profile-changes',
                            '--pref=browser.tabs.warnOnClose=false',
                            '--pref=browser.warnOnQuitShortcut=false'])
            print('Firefox: reattach temporary extension via web-ext on the same profile')
    else:
        profile = descriptor.parent.parent
        if mac and kind == 'brave':
            # Use Brave's own clean profile, distinct from the shared host path.
            profile = Path.home()/'Library/Application Support/BraveSoftware/Brave-Browser'
            profile.mkdir(parents=True, exist_ok=True)
        if mac and (profile/'Default').exists():
            raise RuntimeError('Refusing an existing browser profile')
        defaults = profile/'Default'
        defaults.mkdir(exist_ok=True)
        (defaults/'Preferences').write_text(json.dumps({'download':{
            'prompt_for_download':False,'default_directory':str(home/'Downloads')}}))
        command = [binary, '--user-data-dir='+str(profile),'--load-extension='+str(extension),
                   '--no-first-run','--no-default-browser-check','about:blank']
    if mac and not firefox:
        # Virtual Mac displays can lack EGL. Keep the real window and permissions UI.
        command[1:1] = ['--disable-gpu','--force-renderer-accessibility']
        if INTEL_TAHOE:
            command[1:1] = ['--disable-background-networking','--disable-sync','--disable-background-timer-throttling']
    if first and kind == 'edge':
        command.remove('--load-extension='+str(extension))
        command[-1] = 'edge://extensions/'
    engine = Engine(state)
    bridge = BrowserBridge(state)
    proc = subprocess.Popen(command,env=env,start_new_session=True)
    try:
        if first and kind == 'edge':
            Path('screens').mkdir(exist_ok=True)
            # Let Edge finish creating a window on a cold VM before scanning its controls.
            time.sleep(6)
            subprocess.run(['./mac_prompt','install-edge',str(extension)],check=True,timeout=480 if INTEL_TAHOE else 210)
        wait_for(lambda: '/result/installed' in server.results,'Extension did not load',300 if INTEL_TAHOE else 90)
        wait_for(lambda: any(x.startswith('/result/ping-') for x in server.results),
                 'Host did not answer',45)
        assert '/result/ping-ready' in server.results, sorted(server.results)
        if first:
            first_permission(kind,server)
            print('PASS first permission: initially off, approved, retained after reload')
            # Use native Quit, wait for the browser itself (not just web-ext).
            time.sleep(2)
            before = subprocess.check_output(['./mac_prompt','quit',binary],text=True).strip()
            proc.wait(timeout=35)
            assert not engine.list() and bridge.take() is None
            server.results.clear()
            server.restarted = True
            if kind == 'edge':
                assert command[-1] == 'edge://extensions/'
                command[-1] = base+'/restart-edge'
            proc = subprocess.Popen(command,env=env,start_new_session=True)
            time.sleep(4)
            subprocess.run(['screencapture','-x',f'screens/{kind}-launch.png'],check=True)
            try:
                wait_for(lambda: '/result/ping-ready' in server.results,'No host after restart',50)
            except AssertionError:
                subprocess.run(['screencapture','-x',f'screens/{kind}-no-host.png'],check=True)
                raise
            after = subprocess.check_output(['./mac_prompt','pid',binary],text=True).strip()
            assert before.isdigit() and after.isdigit() and before != after
            print('Browser exited and restarted on same profile:',before,'->',after)
            wait_for(lambda: server.results.intersection({'/result/retained','/result/lost'}),
                     'Missing permission result on restart',20)
            retained = '/result/retained' in server.results
            print('Permission after restart:', 'RETAINED' if retained else 'LOST')
            if not retained:
                print('Recovery only: request permission again after recording loss')
                first_permission(kind,server)
            wait_for(lambda:'/result/restart-ui' in server.results,'Download not paused after restart',45)
            time.sleep(2)
            subprocess.run(['screencapture','-x',f'screens/{kind}-restart.png'],check=True)
        received = set()
        target = tmp/'accepted.bin'
        manual = None
        for _ in range(3):
            item = wait_for(bridge.take,'No capture from browser',60)
            print('Captured:', item.url.removeprefix(base), flush=True)
            assert isinstance(item,Capture) and item.url in (base+'/accept',base+'/decline',base+'/manual')
            assert item.url not in received
            received.add(item.url)
            if item.url.endswith('/accept'):
                if mac:
                    confirm_in_app(engine, item, target, kind)
                else:
                    assert item.commit(lambda: engine.add(item.url,target))
            elif item.url.endswith('/manual'):
                manual = item
                server.manual_ready.set()
            else:
                item.decline()
        assert manual is not None
        wait_for(lambda: '/result/manual-cancelled' in server.results,'Browser did not cancel manual item',45)
        wait_for(lambda: not manual.pending(),'Cancelled browser item still offered to the user',10)
        assert manual.commit(lambda: engine.add(manual.url,tmp/'unexpected.bin')) is None
        wait_for(lambda: target.is_file(),'Engine did not complete')
        assert target.read_bytes()==DATA
        wait_for(lambda: '/result/accept-cancelled' in server.results,'Browser copy not cancelled')
        wait_for(lambda: '/result/decline-complete' in server.results,'Browser did not resume',60)
        assert '/result/accept-complete' not in server.results
        assert not (home/'Downloads'/'vietfetch-accept.bin').exists()
        fallback = home/'Downloads'/'vietfetch-decline.bin'
        wait_for(fallback.is_file,'Browser output missing',5)
        assert fallback.read_bytes()==DATA
        outputs = sorted(x.name for x in (home/'Downloads').iterdir() if x.is_file())
        assert outputs == [fallback.name], outputs
        assert len(engine.list())==1
        if first and not retained:
            print('RECOVERY ONLY: all transfer checks passed after renewed consent')
            raise AssertionError('Optional permission lost after browser quit')
        print('PASS',kind,'VietFetch file verified; original cancelled; declined download completed; manual cancel respected')
    except Exception:
        if INTEL_TAHOE:
            try:
                diagnose(kind,binary)
            except (OSError,subprocess.SubprocessError) as error:
                print('Diagnostic unavailable:',error)
        raise
    finally:
        print('Browser events:',sorted(server.results))
        if proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait(timeout=10)
        bridge.close()
        engine.close()
        server.shutdown()
        server.server_close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('browser',choices=['chrome','edge','brave','firefox'])
    parser.add_argument('binary')
    parser.add_argument('--host',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as folder, ExitStack() as cleanup:
        run(args.browser,args.binary,Path(folder),args.host,cleanup)
