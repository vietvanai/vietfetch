"""Explicit per-user native registration and diagnostics, separate from extension consent."""
import json
import os
from pathlib import Path
import sys
from threading import Thread
from tkinter import ttk, messagebox
import subprocess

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
        if getattr(sys,'frozen',False) and host.resolve()!=components(browser)[0].resolve():
            return 'invalid'
        if data.get(key) != [origin] or not host.is_absolute() or not host.is_file() or not os.access(host,os.X_OK):
            return 'invalid'
        return 'registered'
    except FileNotFoundError:
        return 'missing'
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        return 'invalid'


def components(name):
    exe = Path(sys.executable).resolve()
    root = exe.parents[3] if sys.platform=='darwin' else exe.parents[1]
    if not getattr(sys,'frozen',False):
        root = Path(__file__).resolve().parents[1]/'dist'
    host = root/'VietFetchHost'/('VietFetchHost.exe' if sys.platform=='win32' else 'VietFetchHost')
    extension = root/'browser-integration/browser'/('firefox' if name=='Firefox' else 'chromium')
    if not host.is_file() or host.is_symlink() or not (extension/'manifest.json').is_file():
        raise FileNotFoundError
    return host, extension


def register(name, host):
    subprocess.run([str(host),'--register-browser',name.lower(),'--apply'],timeout=20,check=True,
                   capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if registration(name)!='registered':
        raise ValueError


PAGES={'Chrome':'chrome://extensions', 'Edge':'edge://extensions',
       'Brave':'brave://extensions', 'Firefox':'about:debugging#/runtime/this-firefox'}


def setup_steps(app,owner,name,extension):
    """Show exactly which installed folder or manifest this browser accepts."""
    import tkinter as tk
    vi=app.lang=='vi'
    firefox=name=='Firefox'
    page=PAGES[name]
    target=str(extension/'manifest.json' if firefox else extension)
    win=owner.install_guide=tk.Toplevel(owner)
    title=('Cài tiện ích trên ' if vi else 'Install extension in ')+name
    win.title(title)
    win.transient(owner)
    win.geometry(f'+{max(0,owner.winfo_rootx()+20)}+{max(32,owner.winfo_rooty()+24)}')
    body=ttk.Frame(win,padding=20)
    body.pack(fill='both',expand=True)
    ttk.Label(body,text=title,style='Heading.TLabel').pack(anchor='w')
    ttk.Label(body,text=('Đã đăng ký kết nối. Hoàn tất các bước sau trong '+name+'.' if vi else
                         'Bridge registered. Complete these steps in '+name+'.'),
              foreground=app.c['primary']).pack(anchor='w',pady=(4,12))
    def copy(value):
        try:
            win.clipboard_clear()
            win.clipboard_append(value)
            status.configure(text=('Đã sao chép địa chỉ.' if value==page else 'Đã sao chép đường dẫn.') if vi else 'Copied.')
        except tk.TclError:
            status.configure(text='Hãy chọn và sao chép thủ công.' if vi else 'Select and copy manually.')
    def step(number,label,detail,value=None):
        frame=ttk.Frame(body,style='Panel.TFrame',padding=(14,10))
        frame.pack(fill='x',pady=4)
        ttk.Label(frame,text=f'{number}   {label}',font=('TkDefaultFont',11,'bold'),style='Panel.TLabel').pack(anchor='w')
        ttk.Label(frame,text=detail,style='Panel.TLabel',wraplength=565,justify='left').pack(anchor='w',pady=(4,2))
        if value:
            line=ttk.Frame(frame,style='Panel.TFrame')
            line.pack(fill='x',pady=(5,0))
            entry=ttk.Entry(line,width=48)
            entry.insert(0,value)
            entry.configure(state='readonly')
            entry.pack(side='left',fill='x',expand=True)
            if number==2: entry.xview_moveto(1)
            ttk.Button(line,text='Sao chép' if vi else 'Copy',style='Nav.TButton',
                       command=lambda:copy(value)).pack(side='right',padx=(8,0))
    step(1,'Mở trang tiện ích' if vi else 'Open the extensions page',
         'Dán địa chỉ này vào thanh địa chỉ và nhấn Enter.' if vi else 'Paste this into the address bar and press Enter.',page)
    if firefox:
        detail=('Chọn Tải tiện ích tạm thời (Load Temporary Add-on), rồi chọn tệp dưới đây. Nạp lại sau mỗi lần khởi động Firefox.' if vi else
                'Choose Load Temporary Add-on and select this file. Repeat after restarting Firefox.')
    else:
        detail=('Bật Chế độ nhà phát triển và chọn Tải tiện ích đã giải nén (Load unpacked). Chọn thư mục dưới đây.' if vi else
                'Enable Developer mode, choose Load unpacked and select this folder.')
    if sys.platform=='darwin':
        detail+=(' Dùng ⌘⇧G để dán đường dẫn.' if vi else ' Use ⌘⇧G to paste the path.')
    step(2,('Chọn tệp manifest.json' if firefox else 'Chọn thư mục chromium') if vi else
         ('Select manifest.json' if firefox else 'Select the chromium folder'),detail,target)
    step(3,'Kiểm tra nút Tải về' if vi else 'Check the download button',
         ('Tải lại trang video YouTube. Bấm Tải về ở góc trên bên trái để xem liên kết trong VietFetch. Muốn bắt cả tệp thường, bật Tự động bắt lượt tải trong tiện ích.' if vi else
          'Reload a YouTube video. Use the top left button to review the link in VietFetch. For regular files, turn on automatic capture in the extension.'))
    def folder():
        try:
            if sys.platform=='win32':
                os.startfile(str(extension))
            else:
                subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(extension)])
        except OSError:
            status.configure(text='Dùng đường dẫn ở bước 2.' if vi else 'Use the path in step 2.')
    def close(event=None):
        win.destroy()
        if owner.winfo_exists():
            owner.grab_set()
            owner.focus_set()
    bottom=ttk.Frame(body)
    bottom.pack(fill='x',pady=(12,0))
    ttk.Button(bottom,text='Mở thư mục' if vi else 'Open folder',command=folder).pack(side='left')
    ttk.Button(bottom,text='Xong' if vi else 'Done',style='Primary.TButton',command=close).pack(side='right')
    status=ttk.Label(bottom,foreground=app.c['primary'])
    status.pack(side='left',padx=10)
    win.bind('<Escape>',close)
    win.protocol('WM_DELETE_WINDOW',close)
    win.update_idletasks()
    win.minsize(max(640,win.winfo_reqwidth()),win.winfo_reqheight())
    win.grab_set()
    return win


def browser_rows(app, parent, enable):
    vi = app.lang == 'vi'
    grid = ttk.Frame(parent, style='Panel.TFrame', padding=8)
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
        note.configure(text='Kiểm tra xác nhận cầu nối nội bộ. Quyền tải xuống được hiển thị trong tiện ích.'
                       if vi else 'Checks registration and local bridge. Verify permissions in the extension.')

    def connect(name):
        try:
            host,extension = components(name)
        except FileNotFoundError:
            messagebox.showwarning('VietFetch', 'Thiếu thành phần kết nối. Sao chép cả thư mục VietFetch Preview, gồm VietFetchHost và browser-integration, rồi mở lại ứng dụng.' if vi else
                                   'Copy the entire VietFetch Preview folder including VietFetchHost and browser-integration, then reopen the app.', parent=parent)
            return
        prompt = ('Đăng ký kết nối cho '+name+' và lưu tùy chọn tiếp nhận, tự mở đã chọn? Bạn vẫn cần cài tiện ích và cấp quyền tải xuống.' if vi else
                  'Register '+name+' and enable handoff whenever VietFetch starts? Extension installation and download permission are still required.')
        if not messagebox.askyesno('VietFetch',prompt+'\n\n'+str(host),parent=parent):
            return
        try:
            register(name,host)
            enable()
        except (OSError,ValueError,subprocess.SubprocessError):
            note.configure(text='Kết nối chưa sẵn sàng. Kiểm tra quyền ghi và đường dẫn đăng ký cũ.' if vi else
                           'Setup incomplete. Check write permissions and any previous host registration.')
            return
        note.configure(text=name+(' · Tải lại trang YouTube sau khi nạp tiện ích.' if vi else ' · Reload YouTube after installation.'))
        setup_steps(app,parent.winfo_toplevel(),name,extension)

    def check(name):
        update(name)
        if registration(name)!='registered':
            note.configure(text=name+(' · Chọn Kết nối để đăng ký cầu nối trước.' if vi else ' · Click Connect to register first.'))
            return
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
                                      ('Brave','brave://extensions'),('Firefox','about:debugging'))):
        ttk.Label(grid,text=name,width=12,style='Panel.TLabel',font=('TkDefaultFont',10,'bold')).grid(row=i,column=0,sticky='w')
        labels[name] = ttk.Label(grid,style='Panel.TLabel')
        labels[name].grid(row=i,column=1,sticky='w')
        ttk.Label(grid,text=page,style='Panel.TLabel',foreground=app.c['muted']).grid(row=i,column=2,sticky='w',padx=12)
        ttk.Button(grid,text='Kết nối' if vi else 'Connect',style='Nav.Primary.TButton',
                   command=lambda browser=name: connect(browser)).grid(row=i,column=4,padx=(6,0))
        ttk.Button(grid,text='Kiểm tra' if vi else 'Check',style='Nav.TButton',
                   command=lambda browser=name: check(browser)).grid(row=i,column=3,pady=3)
    return reset


def diagnostics(app,owner):
    """Test a real packaged host and local IPC without inspecting browser profiles."""
    import tkinter as tk
    import struct
    from .video import converter
    vi=app.lang=='vi'
    title='Chẩn đoán kết nối' if vi else 'Connection diagnostics'
    win=tk.Toplevel(owner)
    win.title(title)
    win.geometry(f'620x485+{max(0,owner.winfo_rootx()+32)}+{max(35,owner.winfo_rooty()+36)}')
    win.transient(owner)
    win.grab_set()
    frame=ttk.Frame(win,padding=20)
    frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=title,style='Heading.TLabel').pack(anchor='w')
    ttk.Label(frame,text='VietFetch 0.9.0 RC10   ·   '+('Máy này' if vi else 'This device'),
              style='Muted.TLabel').pack(anchor='w',pady=(2,12))
    grid=ttk.Frame(frame,padding=12,style='Panel.TFrame')
    grid.pack(fill='x')
    grid.columnconfigure(1,weight=1)
    names=['Chrome','Edge','Brave','Firefox','Cầu nối ứng dụng' if vi else 'Desktop bridge','FFmpeg']
    cells=[]
    for i,name in enumerate(names):
        ttk.Label(grid,text=name,style='Panel.TLabel').grid(row=i,column=0,sticky='w',pady=6)
        cell=ttk.Label(grid,text='…',style='Panel.TLabel')
        cell.grid(row=i,column=1,sticky='e')
        cells.append(cell)
    hint=('Chọn Kết nối nếu thiếu đăng ký. Trong tiện ích, chọn Kiểm tra kết nối và xác nhận quyền tải xuống. '
          'Việc đăng ký không tự cấp quyền.' if vi else
          'Use Connect for missing registrations. Check the connection and downloads permission in the extension.')
    ttk.Label(frame,text=hint,style='Muted.TLabel',wraplength=555).pack(anchor='w',pady=12)
    def run():
        again.configure(state='disabled')
        result=[]
        def worker():
            for name in names[:4]:
                result.append(registration(name))
            try:
                host,_=components('Chrome')
                msg=b'{"v":1,"action":"ping"}'
                proc=subprocess.run([str(host)],input=struct.pack('=I',len(msg))+msg,
                                    capture_output=True,timeout=8,check=True,
                                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                out=proc.stdout
                ok=out[:4]==struct.pack('=I',len(out)-4) and json.loads(out[4:]).get('code')=='ready'
            except (OSError,ValueError,subprocess.SubprocessError,struct.error):
                ok=False
            result.extend(['ok' if ok else 'offline','ok' if converter() else 'missing'])
        t=Thread(target=worker,daemon=True)
        t.start()
        labels=({'registered':'Đã đăng ký','missing':'Chưa cài','invalid':'Kiểm tra đường dẫn','ok':'Sẵn sàng','offline':'Chưa kết nối'}
                if vi else {'registered':'Registered','missing':'Missing','invalid':'Check path','ok':'Ready','offline':'Offline'})
        def update():
            if t.is_alive():
                win.after(100,update)
                return
            for cell,value in zip(cells,result):
                cell.configure(text=labels[value],foreground=app.c['primary' if value in ('ok','registered') else 'danger'])
            again.configure(state='normal')
        update()
    actions=ttk.Frame(frame)
    actions.pack(side='bottom',fill='x')
    again=ttk.Button(actions,text='Kiểm tra lại' if vi else 'Refresh',command=run)
    again.pack(side='left')
    ttk.Button(actions,text=app.t('close'),command=win.destroy,style='Primary.TButton').pack(side='right')
    def restore(e):
        if e.widget is win and owner.winfo_exists():
            owner.grab_set()
    win.bind('<Destroy>',restore,add='+')
    win.bind('<Escape>',lambda e:win.destroy())
    run()
    return win
