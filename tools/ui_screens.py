"""Repeatable screenshots of the desktop using isolated synthetic downloads."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from flowdown.app import App, human, default_order
from flowdown.queue_view import queue_window
from flowdown.history_view import open_history
from datetime import datetime,timedelta
from flowdown.statistics_view import open_statistics
from flowdown.browser_bridge import Capture
import threading, math
from flowdown.dashboard import choose_columns
from flowdown.engine import Engine, DownloadError
from flowdown import video
from flowdown.rule_editor import open_rules


def take(window, name):
    if sys.platform=='win32':
        window.update_idletasks()
        if window.winfo_rooty()+window.winfo_height()>window.winfo_screenheight()-48:
            window.geometry('+10+32')
    window.lift()
    window.update()
    time.sleep(.25)
    window.update()
    rect = (window.winfo_rootx(),window.winfo_rooty(),window.winfo_width(),window.winfo_height())
    area = ','.join(map(str,rect))
    if sys.platform == 'win32':
        from PIL import ImageGrab
        x,y,w,h=rect
        ImageGrab.grab(bbox=(x,y,x+w,y+h),all_screens=True).save(f'screens/VietFetch-Win-{name}.png')
    elif sys.platform == 'darwin':
        subprocess.run(['screencapture','-x','-R'+area,f'screens/VietFetch-Mac-{name}.png'],check=True)
    else:
        subprocess.run(['scrot','-a',area,f'screens/VietFetch-{name}.png'],check=True)


def main():
    if os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
        raise SystemExit('Use a dedicated CI display.')
    Path('screens').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, patch.object(Engine,'_dispatch'):
        os.environ['HOME'] = folder
        library = Engine(Path(folder)/'library')
        root = tk.Tk()
        try:
            app = App(root, library, 'vi', 'light')
            width = min(1480,root.winfo_screenwidth()-24)
            height = min(850,root.winfo_screenheight()-110)
            root.geometry(f'{width}x{height}+10+36')
            library.save_folder_rules([['docs.example.org','pdf, docx','Công việc'],
                                       ['','zip, tar.gz, 7z','Bản sao lưu'],
                                       ['media.example.org','','Khóa học']])
            now = datetime.now()
            with library.lock,library.db:
                library.db.executemany('INSERT OR REPLACE INTO traffic_hourly VALUES(?,?,?,?,?)',[
                    ((now-timedelta(hours=i)).strftime('%Y-%m-%d %H'),speed*40,40,speed*2,1 if i%4==0 else 0)
                    for i in range(31*24) for speed in [int((7+4*math.cos(i/34)+3*math.sin(i/2))*1024**2)]])
            for name,status,mb,pct in [('Hướng dẫn.pdf','queued',20,0),('Video 02.mp4','queued',209,0),('Chương 1.zip','queued',148,0),('Ghi âm.wav','completed',90,100),('Ảnh dự án.zip','scheduled',645,0),
                ('Bộ cài.dmg','paused',800,35),('Giáo trình.pdf','completed',14,100),
                ('Tư liệu.zip','queued',258,0),('Bài giảng.mp4','downloading',720,42),
                ('Thiết kế.zip','downloading',512,68)]:
                target = Path(folder)/'Downloads'/('Học tập' if mb in (512,720) else 'Dự án')/name
                target.parent.mkdir(parents=True,exist_ok=True)
                url = 'https://media.example.org/'+str(mb)+'.zip'
                key = library.add(url,target,start=False,balance=True)
                total = mb*1024**2
                library._set(key,state=status,mode='ranged',total=total,downloaded=total*pct//100,
                    scheduled_at=time.time()+86400 if status=='scheduled' else None,queue_name='Học tập')
                if status=='downloading':
                    fractions = [100,100,70,40,90,72,72,0] if mb==512 else [100,100,66,70,0,0,0,0]
                    library.progress[key] = dict(speed=mb*16384, segments=tuple((total*n//800,total//8) for n in fractions))
            app.selected = key
            app.refresh()
            root.update()
            app.refresh()
            # Deterministic historical samples only in the offline visual fixture.
            rates = app.rates[key]
            rates.history.extend((i, n*1024**2) for i,n in enumerate(
                [0,2,4,3,5,5,4,7,8,6,5,6,7,4,4,5,4,6,7,8,7,6,8,8,7,5,6,8,9,7,8]))
            rates.workers = tuple(n*1024**2 for n in (2.3,1.4,2.5,1.8))
            rates.when = float('inf')
            app.history.last = float('inf')
            app.history.samples.clear()
            app.history.samples.extend((i, (13+3*math.sin(i/7)+2*math.sin(i/3)+math.sin(i*1.5))*1024**2)
                                       for i in range(301))
            def panels(suffix):
                app.tree.selection_set(key)
                app.on_select()
                take(root,'Manager'+suffix)
                win=app.open_mini(key)
                win.geometry('414x166+160+120')
                take(win,'Mini'+suffix)
                win.destroy()
                win=app.show_completed([next(r for r in app.current.values() if r['state']=='completed' and r['name'].endswith('pdf'))])
                win.geometry('434x184+160+120')
                take(win,'Complete'+suffix)
                win.destroy()
                win=queue_window(app,default_order,human)
                take(win,'Queue'+suffix)
                win.destroy()
                win=open_history(app,human)
                for period in ('day','week','month'):
                    win.select_period(period)
                    take(win,'Speed-'+period+suffix)
                win.destroy()
                win=app.add_dialog(initial_url='https://www.youtube.com/watch?v=VfDemo12345')
                take(win,'YouTubeReview'+suffix)
                win.quality.choices.current(4)
                release=threading.Event()
                def hold(key):
                    release.wait(10)
                    raise DownloadError(video.NETWORK)
                with patch.object(video,'inspect_video',side_effect=hold):
                    try:
                        win.quality.inspect.invoke()
                        take(win,'VideoWait'+suffix)
                        win.quality.inspect.invoke()
                    finally:
                        release.set()
                win.quality.present(video.Inspection('Video minh họa · Khám phá vịnh Hạ Long',(
                    video.Variant(1080,103811722,True),video.Variant(720,55222221,True),
                    video.Variant(480,28202555,False),video.Variant(360,14071123,False))))
                take(win,'Quality'+suffix)
                from flowdown.video_compare import compare
                chooser=compare(win.quality)
                take(chooser,'VideoCompare'+suffix)
                chooser.budget.current(2)
                chooser.budget.event_generate('<<ComboboxSelected>>')
                chooser.update()
                assert chooser.formats.selection()==('480',)
                take(chooser,'VideoBudget'+suffix)
                chooser.confirm.invoke()
                assert win.quality.height==480
                take(win,'VideoSelected'+suffix)
                win.quality.present(video.Inspection('Video minh họa · Khám phá vịnh Hạ Long',(
                    video.Variant(1080,103811722,True),video.Variant(720,None,True))))
                chooser=compare(win.quality)
                chooser.update()
                chooser.budget.current(2)
                chooser.budget.event_generate('<<ComboboxSelected>>')
                take(chooser,'VideoUnknown'+suffix)
                assert chooser.confirm.instate(['disabled'])
                chooser.close_compare()
                win.quality.present(DownloadError(video.NETWORK))
                take(win,'VideoNetwork'+suffix)
                win.quality.present(DownloadError(video.SIGN_IN))
                take(win,'SignIn'+suffix)
                win.quality.present(DownloadError(video.GONE))
                take(win,'VideoUnavailable'+suffix)
                win.quality.present(DownloadError(video.PRIVATE))
                take(win,'VideoRestricted'+suffix)
                win.destroy()
                # Exercise recovery on one disposable task. Never touch a live video.
                retry_id=library.add('https://youtu.be/VfDemo12345',library.data_dir/'Ha Long.mp4',
                                     start=False,video_height=720)
                def fail_video(reason):
                    library._set(retry_id,state='error',mode='single',error=reason)
                    app.refresh()
                fail_video(video.SIGN_IN)
                app.open_monitor(retry_id)
                monitor=app.monitors[retry_id]
                monitor.geometry('650x610+125+45')
                take(monitor,'RecoverySignIn'+suffix)
                assert monitor.recovery.winfo_ismapped()
                fail_video(video.NETWORK)
                take(monitor,'RecoveryNetwork'+suffix)
                fail_video(video.LIMIT)
                take(monitor,'RecoveryLimit'+suffix)
                with patch.object(video,'inspect_video',side_effect=DownloadError(video.SIGN_IN)):
                    dialog=app.resume(retry_id,monitor)
                    quality=dialog.quality
                    def settle():
                        until=time.monotonic()+6
                        while quality.lookup is not None and time.monotonic()<until:
                            root.update()
                            time.sleep(.02)
                        assert quality.lookup is None
                    settle()
                assert quality.start.instate(['disabled'])
                take(dialog,'RecheckBlocked'+suffix)
                sample=video.Inspection('Video minh họa · Khám phá vịnh Hạ Long',(
                    video.Variant(1080,103811722,True),video.Variant(480,28202555,False),
                    video.Variant(360,14071123,False)))
                with patch.object(video,'inspect_video',return_value=sample):
                    quality.inspect.invoke()
                    settle()
                assert quality.height==480 and not quality.start.instate(['disabled'])
                take(dialog,'RecheckReady'+suffix)
                assert library._get(retry_id)['state']=='error'
                dialog.destroy()
                monitor.destroy()
                library.remove(retry_id)
                link='https://www.youtube.com/watch?v=VfDemo12345'
                demo=[(link,'Vinh Ha Long.mp4',720,'Video',0),
                      ('https://docs.example.org/atlas.pdf','Bản đồ Việt Nam.pdf',0,'Tài liệu',18),
                      ('https://media.example.org/archive.zip','Tư liệu.zip',0,'Dự án',64),
                      ('https://media.example.org/archive.zip','Tư liệu dự phòng.zip',0,'Sao lưu',0)]
                missing=[]
                for source,filename,quality_limit,group,received in demo:
                    task=library.add(source,library.data_dir/filename,start=False,video_height=quality_limit)
                    missing.append(task)
                    with library.lock:
                        library.urls.pop(task)
                        library._set(task,state='needs_link',queue_name=group,downloaded=received*1024**2)
                app.refresh()
                take(root,'RelinkManager'+suffix)
                add=app.add_dialog(initial_url='https://youtu.be/VfDemo12345')
                take(add,'RelinkDuplicate'+suffix)
                assert add.recover.winfo_ismapped()
                add.destroy()
                match=app.relink_dialog()
                match.links.insert('1.0','\n'.join(['https://youtu.be/VfDemo12345',demo[1][0],demo[2][0],
                    'https://example.org/other.zip',link,'tệp thiếu địa chỉ']))
                take(match,'RelinkInput'+suffix)
                match.primary.invoke()
                assert len(match.rows)==7
                take(match,'RelinkPreview'+suffix)
                match.toggle(3)
                match.primary.invoke()
                assert len(match.restored)==3 and all(library._get(i)['state']=='paused' for i in match.restored)
                take(match,'RelinkDone'+suffix)
                match.destroy()
                for task in missing:
                    library.remove(task)
                app.refresh()
                win = open_statistics(app, human)
                take(win,'Statistics'+suffix)
                win.select_period(300)
                take(win,'History'+suffix)
                win.destroy()
                example = 'https://docs.example.org/Thiet-ke-san-pham.pdf'
                win = app.add_dialog()
                next(child for child in win.winfo_children()[0].winfo_children()
                     if type(child) is ttk.Entry).insert(0,example)
                take(win,'Add'+suffix)
                win.destroy()
                win = app.add_dialog(initial_url=example,capture=Capture(example,'Tài liệu thiết kế.pdf',threading.Event()))
                take(win,'Review'+suffix)
                win.destroy()
                win = app.add_dialog(initial_url=url)
                take(win,'Duplicate'+suffix)
                win.destroy()
                win = choose_columns(app)
                win.update()
                def validate_buttons(parent):
                    for widget in parent.winfo_children():
                        if isinstance(widget,ttk.Button):
                            assert widget.winfo_ismapped() and widget.winfo_height()>=widget.winfo_reqheight(),widget
                        validate_buttons(widget)
                validate_buttons(win)
                take(win,'Columns'+suffix)
                win.destroy()
                app.open_monitor(key)
                win = app.monitors[key]
                win.geometry('650x610+125+45')
                take(win,'Segments'+suffix)
                win.tabs.select(1)
                take(win,'Workers'+suffix)
                win.destroy()
                win = app.browser_dialog(welcome=True)
                take(win,'Welcome'+suffix)
                from flowdown.integration import setup_steps, PAGES
                example=Path(r'C:\Apps\VietFetch Preview' if sys.platform=='win32' else '/Applications/VietFetch Preview')
                for browser in PAGES:
                    folder=example/'browser-integration/browser'/('firefox' if browser=='Firefox' else 'chromium')
                    guide=setup_steps(app,win,browser,folder)
                    take(guide,'Setup'+browser+suffix)
                    guide.destroy()
                    win.grab_set()
                win.destroy()
                win = app.browser_dialog()
                take(win,'Handoff'+suffix)
                from flowdown.integration import diagnostics
                check=diagnostics(app,win)
                take(check,'Diagnostics'+suffix)
                check.destroy()
                win.destroy()
            panels('')
            app.toggle_details()
            take(root,'List')
            app.toggle_details()
            app.toggle_theme()
            panels('-Dark')
            app.tree.selection_set(*app.tree.get_children()[:2])
            take(root,'Selection')
            if width > 1020:
                root.geometry('1000x650+20+45')
            root.update()
            app.set_filter('active')
            take(root,'Compact')
            app.toggle_theme()
            if sys.platform in ('darwin','win32'):
                return
            app.tree.selection_set(key)
            win=open_rules(app)
            take(win,'Rules')
            win.destroy()
        finally:
            library.close()
            root.destroy()


if __name__=='__main__':
    # Tk variables must be finalized on the UI thread, never by the scheduler.
    import gc
    gc.disable()
    try:
        main()
    finally:
        gc.collect()
        gc.enable()
