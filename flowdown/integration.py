"""Read-only native registration diagnostics, separate from extension consent."""
import json
import os
from pathlib import Path
import sys
from threading import Thread
from tkinter import ttk

from .browser_bridge import HOST, forward


def location(browser):
    name = HOST+'.json'
    home = Path.home()
    if sys.platform == 'darwin':
        directory = {'Chrome':'Google/Chrome','Edge':'Microsoft Edge','Brave':'Google/Chrome','Firefox':'Mozilla'}
        return home/'Library'/'Application Support'/directory[browser]/'NativeMessagingHosts'/name
    if sys.platform == 'win32':
        import winreg
        directory = {'Chrome':r'Google\Chrome','Edge':r'Microsoft\Edge','Brave':r'BraveSoftware\Brave-Browser','Firefox':'Mozilla'}
        key = 'Software\\'+directory[browser]+'\\NativeMessagingHosts\\'+HOST
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            return Path(winreg.QueryValueEx(handle, '')[0])
    if browser == 'Firefox':
        return home/'.mozilla'/'native-messaging-hosts'/name
    directory = {'Chrome':'google-chrome','Edge':'microsoft-edge','Brave':'BraveSoftware/Brave-Browser'}
    return Path(os.environ.get('XDG_CONFIG_HOME',home/'.config'))/directory[browser]/'NativeMessagingHosts'/name


def registration(browser):
    try:
        path = location(browser)
        if not path.is_file():
            return 'missing'
        if path.stat().st_size > 65536:
            return 'invalid'
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or data.get('name') != HOST or data.get('type') != 'stdio':
            return 'invalid'
        key, origin = (('allowed_extensions','handoff@vietfetch.local') if browser == 'Firefox'
                       else ('allowed_origins','chrome-extension://ckkboiobggcfgonlichhndcgfjoghban/'))
        host = Path(data['path'])
        if data.get(key) != [origin] or not host.is_absolute() or not host.is_file() or not os.access(host,os.X_OK):
            return 'invalid'
        return 'registered'
    except FileNotFoundError:
        return 'missing'
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        return 'invalid'


def browser_rows(app, parent):
    vi = app.lang == 'vi'
    grid = ttk.Frame(parent, style='Panel.TFrame', padding=10)
    grid.pack(fill='x')
    grid.columnconfigure(1, weight=1)
    labels = {}
    messages = {'registered':'Đã đăng ký','invalid':'Cần sửa đăng ký','missing':'Chưa đăng ký'} if vi else {
        'registered':'Registered','invalid':'Check configuration','missing':'Unregistered'}
    note = ttk.Label(parent, style='Muted.TLabel', wraplength=665)
    note.pack(anchor='w', pady=6)

    def update(name):
        state = registration(name)
        labels[name].configure(text=messages[state],foreground=app.c[{
            'registered':'primary','invalid':'danger','missing':'muted'}[state]])

    def reset():
        for browser in labels:
            update(browser)
        note.configure(text='Kiểm tra đăng ký và cầu nối nội bộ. Xác nhận quyền trong tiện ích.'
                       if vi else 'Checks registration and local bridge. Verify permissions in the extension.')

    def check(name):
        update(name)
        bridge = app.bridge
        if not bridge:
            note.configure(text=app.t('browser_off'))
            return
        result = []
        note.configure(text='Đang kiểm tra…' if vi else 'Checking…')
        def ping():
            result.append(forward(app.engine.data_dir, {'v':1,'action':'ping'})['code']=='ready')
        thread = Thread(target=ping, daemon=True)
        thread.start()
        def finish():
            if app.bridge is not bridge:
                return
            if thread.is_alive():
                note.after(100, finish)
                return
            ok = result and result[0]
            msg = ('Cầu nối nội bộ phản hồi' if vi else 'Local bridge responding') if ok else (
                   'Cầu nối không phản hồi' if vi else 'Local bridge unavailable')
            note.configure(text=name+' · '+msg+(' · Kiểm tra quyền trong tiện ích.' if vi else ' · Verify extension permissions.'))
        finish()

    for i, (name, page) in enumerate((('Chrome','chrome://extensions'),('Edge','edge://extensions'),
                                      ('Brave','brave://extensions'),('Firefox','about:addons'))):
        ttk.Label(grid,text=name,width=12,style='Panel.TLabel',font=('TkDefaultFont',10,'bold')).grid(row=i,column=0,sticky='w')
        labels[name] = ttk.Label(grid,style='Panel.TLabel')
        labels[name].grid(row=i,column=1,sticky='w')
        ttk.Label(grid,text=page,style='Panel.TLabel',foreground=app.c['muted']).grid(row=i,column=2,sticky='w',padx=12)
        ttk.Button(grid,text='Kiểm tra' if vi else 'Check',style='Nav.TButton',
                   command=lambda browser=name: check(browser)).grid(row=i,column=3,pady=3)
    return reset
