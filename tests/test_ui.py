"""Display-required integration tests. Run with xvfb on Linux or a real desktop."""
import gc
import os
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk
import unittest
from pathlib import Path
from flowdown.app import App
from flowdown.engine import Engine
from test_engine import Server, DATA, SHA


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)

@unittest.skipIf(sys.platform.startswith('linux') and not os.environ.get('DISPLAY'),'GUI display not available')
class TestDesktop(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.folder=Path(self.temp.name)
        self.root=tk.Tk(); self.engine=Engine(self.folder/'library'); self.app=App(self.root,self.engine,'en'); self.root.update()
        self.server=Server(); self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start(); self.base=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.engine.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.root.destroy()
        self.temp.cleanup()
        # Release cycles while the Tk thread still owns the interpreter.
        self.app = self.root = None
        gc.collect()
    def wait(self,predicate,timeout=6):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            self.root.update()
            if predicate():return
            time.sleep(.02)
        self.fail('GUI condition timed out')
    def test_relink_shared_source_explicit_pick_and_reveal(self):
        url = self.base+'/file'
        keys = [self.engine.add(url,self.folder/name,start=False) for name in ('first.bin','other.bin')]
        for key in keys:
            self.engine.urls.pop(key)
            self.engine._set(key,state='needs_link')
        self.app.refresh()
        self.root.update()
        self.assertTrue(self.app.restore_button.winfo_ismapped())
        win = self.app.relink_dialog()
        win.links.insert('1.0',url)
        win.primary.invoke()
        self.root.update()
        self.assertEqual(len(win.rows),2)
        self.assertTrue(win.primary.instate(['disabled']))
        win.back.invoke()
        self.assertEqual(win.links.get('1.0','end-1c'),url)
        win.primary.invoke()
        win.toggle(1)
        chosen = win.rows[1].task
        win.primary.invoke()
        self.assertEqual(win.restored,(chosen,))
        self.assertEqual(win.links.get('1.0','end-1c'),'')
        self.assertEqual(self.engine.urls,{chosen:url})
        self.assertEqual(self.engine._get(chosen)['state'],'paused')
        win.primary.invoke()
        self.root.update()
        self.assertEqual(self.app.tree.selection(),(chosen,))
        self.assertFalse(self.server.requested)

    def test_relink_from_duplicate_does_not_create_a_copy(self):
        url = self.base+'/file'
        key = self.engine.add(url,self.folder/'file.bin',start=False)
        self.engine.urls.pop(key)
        self.engine._set(key,state='needs_link')
        self.app.refresh()
        add = self.app.add_dialog(initial_url=url)
        self.root.update()
        self.assertTrue(add.recover.winfo_ismapped())
        add.recover.invoke()
        self.root.update()
        win = next(w for w in descendants(self.root) if isinstance(w,tk.Toplevel) and hasattr(w,'restored'))
        self.assertEqual(win.rows[0].task,key)
        win.primary.invoke()
        self.assertEqual(win.restored,(key,))
        self.assertEqual(len(self.engine.list()),1)
        self.assertFalse(self.server.requested)
        win.destroy()

    def test_add_dialog_download_and_filters(self):
        self.app.add_dialog(); self.root.update(); w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel))
        entries=[x for x in descendants(w) if type(x) is ttk.Entry]
        self.assertEqual(len(entries),5)
        for i,val in enumerate([self.base+'/file',str(self.folder/'actual.bin'),SHA,'4','0']):
            entries[i].delete(0,'end'); entries[i].insert(0,val)
        button=next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Add and download')
        self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),w.winfo_rooty()+w.winfo_height())
        button.invoke()
        self.wait(lambda:any(r['state']=='completed' for r in self.engine.list())); self.app.refresh(); self.root.update()
        self.assertEqual((self.folder/'actual.bin').read_bytes(),DATA); self.assertEqual(len(self.app.tree.get_children()),1)
        self.app.set_filter('paused'); self.assertEqual(len(self.app.tree.get_children()),0)
        self.app.set_filter('completed'); self.assertEqual(len(self.app.tree.get_children()),1)
        self.app.search.set('missing'); self.app.refresh(); self.assertEqual(len(self.app.tree.get_children()),0)
    def test_theme_locale_and_window(self):
        self.app.toggle_theme(); self.root.update(); self.assertEqual(self.app.theme,'dark')
        self.app.toggle_language(); self.root.update(); self.assertEqual(self.app.tree.heading('file')['text'],'Tên tệp')
        self.root.geometry('1000x650'); self.root.update()
        for b in self.app.buttons.values():
            self.assertLessEqual(b.winfo_rootx()+b.winfo_width(),self.root.winfo_rootx()+self.root.winfo_width())
            self.assertTrue(b.winfo_ismapped());self.assertLessEqual(b.winfo_rooty()+b.winfo_height(),b.master.winfo_rooty()+b.master.winfo_height());self.assertLessEqual(b.winfo_rooty()+b.winfo_height(),self.app.footer.winfo_rooty())
        for b in self.app.nav.values(): self.assertTrue(b.winfo_ismapped())
    def test_batch_preview_confirm_real_download(self):
        self.app.batch_dialog(); self.root.update(); w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel))
        text=next(x for x in descendants(w) if isinstance(x,tk.Text)); text.insert('1.0',self.base+'/file\n'+self.base+'/single')
        entry=next(x for x in descendants(w) if isinstance(x,ttk.Entry)); entry.delete(0,'end'); entry.insert(0,str(self.folder))
        buttons={x.cget('text'):x for x in descendants(w) if isinstance(x,ttk.Button)}
        self.assertEqual(str(buttons['Confirm downloads'].cget('state')),'disabled')
        buttons['Preview'].invoke(); self.root.update(); self.assertEqual(str(buttons['Confirm downloads'].cget('state')),'normal')
        self.assertLessEqual(buttons['Confirm downloads'].winfo_rooty()+buttons['Confirm downloads'].winfo_height(),w.winfo_rooty()+w.winfo_height())
        buttons['Confirm downloads'].invoke(); self.wait(lambda:len(self.engine.list())==2 and all(r['state']=='completed' for r in self.engine.list()))
        self.assertEqual((self.folder/'Khác'/'file').read_bytes(),DATA); self.assertEqual((self.folder/'Khác'/'single').read_bytes(),DATA)
    def test_schedule_dialog_and_cancel(self):
        from flowdown.schedule import format_time
        id=self.engine.add(self.base+'/file',self.folder/'scheduled.bin',start=False)
        self.app.selected=id;self.app.refresh();self.root.update()
        self.app.buttons['schedule'].invoke();self.root.update()
        w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel))
        entries=[x for x in descendants(w) if type(x) is ttk.Entry]
        self.assertEqual(len(entries),2)
        entries[0].delete(0,'end');entries[0].insert(0,format_time(time.time()+60))
        b=next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Save schedule')
        self.assertLessEqual(b.winfo_rooty()+b.winfo_height(),w.winfo_rooty()+w.winfo_height())
        b.invoke();self.root.update();self.assertEqual(self.app.filter,'scheduled');self.assertEqual(self.engine.list()[0]['state'],'scheduled')
        self.app.selected=id;self.app.refresh();self.app.buttons['schedule'].invoke();self.root.update()
        w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel))
        next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Cancel schedule').invoke();self.root.update()
        self.assertEqual(self.engine.list()[0]['state'],'paused');self.assertEqual(self.server.requested,[])

    def test_vietfetch_logo_and_theme(self):
        self.assertEqual(self.root.title(),'VietFetch 0.9.0')
        self.assertEqual(self.app.brand_label.cget('text'),'VietFetch')
        self.assertEqual(self.app.brand_image.width(),168)
        self.assertEqual(self.app.window_icon.width(),64)
        light=self.app.brand_image.get(5,9)
        self.app.toggle_theme(); self.root.update()
        self.assertEqual(self.app.brand_image.width(),168)
        self.assertNotEqual(light,self.app.brand_image.get(5,9))
        self.assertLessEqual(self.app.brand_label.winfo_width(),170)
        self.app.toggle_language(); self.root.update()
        self.assertEqual(self.app.brand_label.cget('text'),'VietFetch')

    def test_download_settings_dialog(self):
        self.app.settings_dialog();self.root.update();w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel))
        entries=[x for x in descendants(w) if type(x) is ttk.Entry]
        self.assertEqual(len(entries),2)
        for e,value in zip(entries,('2048','3')):e.delete(0,'end');e.insert(0,value)
        button=next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Save')
        self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),w.winfo_rooty()+w.winfo_height());button.invoke();self.root.update()
        self.assertEqual(self.engine.settings(),{'global_limit':2097152,'max_retries':3});self.assertIn('2.0 MiB/s',self.app.footer.cget('text'))

    def test_queue_dialog_and_group_filter(self):
        a=self.engine.add(self.base+'/file',self.folder/'a.bin',start=False);b=self.engine.add(self.base+'/file',self.folder/'b.bin',start=False)
        self.app.selected=a;self.app.refresh();self.root.update();self.app.buttons['queue_edit'].invoke();self.root.update();w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel))
        group, priority, limit = [x for x in descendants(w) if isinstance(x,ttk.Combobox)]
        group.set('Work')
        priority.current(2)
        limit.set('512')
        next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Save').invoke();self.root.update()
        r=next(r for r in self.engine.list() if r['id']==a);self.assertEqual((r['queue_name'],r['priority']),('Work',1))
        self.assertEqual(r['speed_limit'],512*1024)
        self.app.group_combo.current(2);self.app.select_group();self.root.update();self.assertEqual(self.app.tree.get_children(),(a,))
        self.app.toggle_language();self.root.update();self.assertEqual(self.app.tree.get_children(),(a,));self.assertIn('Work',self.app.group_combo.get())
        self.app.group_combo.current(1);self.app.select_group();self.root.update();self.assertEqual(self.app.tree.get_children(),(b,))

    def test_auto_capture_decisions(self):
        from flowdown.browser_bridge import Capture
        for accept in (False, True):
            capture = Capture(self.base+'/file', 'archive.zip', threading.Event())
            self.app.add_dialog(initial_url=capture.url, capture=capture)
            self.root.update()
            w = next(x for x in self.root.winfo_children()
                     if isinstance(x, tk.Toplevel) and x.title() == 'Review browser link')
            url, dest, checksum, *_ = [x for x in descendants(w) if type(x) is ttk.Entry]
            self.assertTrue(url.instate(['readonly']))
            self.assertEqual(Path(dest.get()).name, 'archive.zip')
            target = self.folder/'archive.zip'
            dest.delete(0, 'end')
            dest.insert(0, str(target))
            checksum.insert(0, SHA)
            timer = next(x for x in descendants(w) if isinstance(x,ttk.Progressbar))
            self.assertTrue(0 < float(timer['value']) <= 90)
            self.assertTrue(capture.pending())
            self.assertEqual(self.server.requested, [])
            action = 'Add and download' if accept else 'Use browser'
            next(x for x in descendants(w) if isinstance(x, ttk.Button) and x.cget('text') == action).invoke()
            self.root.update()
            self.assertTrue(capture.done.is_set())
            self.assertEqual(capture.accepted, accept)
            if not accept:
                self.assertEqual(self.engine.list(), [])
                self.assertEqual(self.server.requested, [])
        self.wait(lambda: self.engine.list()[0]['state'] == 'completed')
        self.assertEqual(len(self.engine.list()), 1)
        self.assertEqual(target.read_bytes(), DATA)

    def test_browser_guide_and_preselected_height(self):
        from flowdown.integration import setup_steps,PAGES
        from flowdown.browser_bridge import forward
        w=self.app.browser_dialog()
        self.root.update()
        next(b for b in descendants(w) if isinstance(b,ttk.Button) and b.cget('text')=='Enable handoff').invoke()
        for name,page in PAGES.items():
            path=self.folder/('firefox' if name=='Firefox' else 'chromium')
            guide=setup_steps(self.app,w,name,path)
            self.root.update()
            entries=[e.get() for e in descendants(guide) if type(e) is ttk.Entry]
            self.assertEqual(entries,[page,str(path/'manifest.json' if name=='Firefox' else path)])
            if name!='Firefox':
                next(b for b in descendants(guide) if isinstance(b,ttk.Button) and b.cget('text')=='Done').invoke()
                self.root.update()
                self.assertIs(self.root.grab_current(),w)
        msg=dict(v=1,action='offer',height=720,url='https://www.youtube.com/watch?v=VfDemo12345')
        self.assertEqual(forward(self.engine.data_dir,msg)['code'],'queued')
        self.wait(lambda:not w.winfo_exists())
        review=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel) and x.title()=='Review browser link')
        self.assertEqual(review.quality.height,720)
        self.assertFalse(self.engine.list())
        review.destroy()
        self.app._stop_bridge()

    def test_compare_and_choose_without_creating_downloads(self):
        from flowdown.video import Inspection,Variant
        from flowdown.video_compare import compare
        dialog=self.app.add_dialog(initial_url='https://www.youtube.com/watch?v=VfDemo12345')
        self.root.update()
        quality=dialog.quality
        quality.present(Inspection('Public clip',(
            Variant(1080,110*1024**2,True),Variant(720,50*1024**2,True),Variant(360,None,False))))
        win=compare(quality)
        self.root.update()
        self.assertEqual(win.formats.selection(),('1080',))
        win.budget.current(1)
        win.budget.event_generate('<<ComboboxSelected>>')
        self.root.update()
        self.assertFalse(win.formats.selection())
        self.assertTrue(win.confirm.instate(['disabled']))
        win.budget.current(2)
        win.budget.event_generate('<<ComboboxSelected>>')
        self.root.update()
        self.assertEqual(win.formats.selection(),('720',))
        win.confirm.invoke()
        self.root.update()
        self.assertEqual(quality.height,720)
        self.assertFalse(self.engine.list())
        dialog.destroy()

    def test_discard_pending_results_and_clear_blocker(self):
        from flowdown.video import Inspection,Variant,SIGN_IN
        from flowdown.engine import DownloadError
        from unittest.mock import patch
        dialog=self.app.add_dialog(initial_url='https://www.youtube.com/watch?v=VfDemo12345')
        quality=dialog.quality
        busy=threading.Event()
        done=threading.Event()
        def check(key):
            busy.set()
            done.wait(3)
            return Inspection('Old title',(Variant(360,None,False),))
        with patch('flowdown.video.inspect_video',side_effect=check):
            quality.inspect.invoke()
            try:
                self.assertTrue(busy.wait(2))
                self.assertTrue(quality.start.instate(['disabled']))
                quality.inspect.invoke()
                self.assertIsNone(quality.lookup)
                self.assertTrue(quality.start.instate(['!disabled']))
                quality.present(DownloadError(SIGN_IN))
                self.assertTrue(quality.start.instate(['disabled']))
                quality.source.set('https://www.youtube.com/watch?v=VfDemo54321')
            finally:
                done.set()
        self.root.update()
        self.assertIsNone(quality.info)
        self.assertTrue(quality.start.instate(['!disabled']))
        self.assertEqual(quality.key,'VfDemo54321')
        dialog.destroy()

    def test_recheck_video_is_explicit_and_reuses_task(self):
        from unittest.mock import patch
        from flowdown import video
        from flowdown.engine import DownloadError
        with patch.object(self.engine, '_dispatch'):
            job = self.engine.add('https://youtu.be/VfDemo12345?si=hidden', self.folder/'sample.mp4',
                                  start=False, video_height=720)
            self.engine._set(job, state='error', mode='single', error=video.SIGN_IN)
            self.app.refresh()
            self.app.open_monitor(job)
            self.root.update()
            monitor = self.app.monitors[job]
            self.assertEqual(monitor.action.cget('text'), 'Recheck video')
            self.assertTrue(monitor.recovery.winfo_manager())
            self.assertFalse(monitor.tabs.winfo_manager())
            with patch('flowdown.video_recovery.webbrowser.open_new_tab') as opened:
                monitor.recovery.open.invoke()
                opened.assert_called_once_with('https://www.youtube.com/watch?v=VfDemo12345')
            with patch.object(video, 'inspect_video', side_effect=DownloadError(video.SIGN_IN)):
                window = self.app.resume(job, monitor)
                quality = window.quality
                self.wait(lambda: quality.lookup is None)
            self.assertTrue(quality.start.instate(['disabled']))
            self.assertEqual(self.engine._get(job)['state'], 'error')
            sample = video.Inspection('New title', (video.Variant(480, 2048, False),))
            with patch.object(video, 'inspect_video', return_value=sample):
                quality.inspect.invoke()
                self.wait(lambda: quality.lookup is None)
            self.assertEqual(quality.height, 480)
            self.assertEqual(self.engine._get(job)['state'], 'error')
            self.assertFalse(quality.start.instate(['disabled']))
            quality.start.invoke()
            self.root.update()
            record, = self.engine.list()
            self.assertEqual((record['id'], record['name'], record['video_height']), (job, 'sample.mp4', 480))
            self.assertFalse(monitor.recovery.winfo_manager())
            self.assertTrue(monitor.tabs.winfo_manager())
            self.assertFalse(self.server.requested)

    def test_video_quality_before_lookup(self):
        dialog=self.app.add_dialog(initial_url='https://www.youtube.com/watch?v=VfDemo12345')
        quality=dialog.quality
        self.assertEqual(len(quality.choices['values']),9)
        self.assertEqual(quality.height,0)
        quality.choices.current(4)
        self.assertEqual(quality.height,720)
        self.assertIn('720p',quality.choices.get())
        from unittest.mock import patch
        from flowdown.video import Inspection,Variant
        sample=Inspection('Sample',tuple(Variant(h,12345,True) for h in [1080,480,360]))
        with patch('flowdown.video.inspect_video',return_value=sample):
            quality.probe()
            self.wait(lambda:quality.lookup is None)
        self.assertEqual(quality.height,480)
        paths=[w for w in descendants(dialog) if type(w) is ttk.Entry]
        self.assertEqual(Path(paths[1].get()).name,'Sample.mp4')
        paths[1].delete(0,'end')
        paths[1].insert(0,str(self.folder/'mine.mp4'))
        quality.present(sample)
        self.assertEqual(Path(paths[1].get()).name,'mine.mp4')
        from flowdown.video import SIGN_IN
        from flowdown.engine import DownloadError
        quality.present(DownloadError(SIGN_IN))
        self.assertEqual(quality.blocker,SIGN_IN)
        next(w for w in descendants(dialog) if isinstance(w,ttk.Button) and w.cget('text')=='Add and download').invoke()
        with patch('flowdown.quality_view.webbrowser.open_new_tab') as opener:
            quality.open.invoke()
            opener.assert_called_once_with('https://www.youtube.com/watch?v=VfDemo12345')
        quality.present(sample)
        self.assertIsNone(quality.blocker)
        self.assertFalse(self.engine.list())
        dialog.destroy()

    def test_browser_handoff_consent_and_real_download(self):
        from flowdown.browser_bridge import forward, SESSION
        self.assertIsNone(self.app.bridge)
        self.app.browser_button.invoke();self.root.update()
        w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel))
        next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Enable handoff').invoke();self.root.update()
        self.assertIsNotNone(self.app.bridge);self.assertTrue((self.engine.data_dir/SESSION).exists())
        next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Close').invoke();self.root.update()
        msg={'v':1,'action':'offer','url':self.base+'/file?token=FIXTURE'}
        self.assertEqual(forward(self.engine.data_dir,msg)['code'],'queued')
        self.wait(lambda:any(isinstance(x,tk.Toplevel) and x.title()=='Review browser link' for x in self.root.winfo_children()))
        self.assertEqual(self.engine.list(),[]);self.assertEqual(self.server.requested,[])
        w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel));next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Cancel').invoke();self.root.update()
        self.assertEqual(self.engine.list(),[])
        self.assertEqual(forward(self.engine.data_dir,msg)['code'],'queued')
        self.wait(lambda:any(isinstance(x,tk.Toplevel) and x.title()=='Review browser link' for x in self.root.winfo_children()))
        w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel));entries=[x for x in descendants(w) if type(x) is ttk.Entry]
        self.assertEqual(entries[0].get(),msg['url']);self.assertEqual(Path(entries[1].get()).name,'file')
        entries[1].delete(0,'end')
        entries[1].insert(0,str(self.folder/'browser.bin'));entries[2].insert(0,SHA)
        button=next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Add and download');self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),w.winfo_rooty()+w.winfo_height());button.invoke()
        self.wait(lambda:len(self.engine.list())==1 and self.engine.list()[0]['state']=='completed');self.assertEqual((self.folder/'browser.bin').read_bytes(),DATA)
        self.app.browser_button.invoke();self.root.update();w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel) and x.title()=='Browser');next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Disable handoff').invoke()
        self.assertEqual(forward(self.engine.data_dir,msg)['code'],'unavailable');self.assertFalse((self.engine.data_dir/SESSION).exists())

    def test_category_and_group_actions_scope(self):
        from unittest.mock import patch
        a=self.engine.add(self.base+'/slow',self.folder/'a.pdf',start=False)
        b=self.engine.add(self.base+'/file',self.folder/'b.zip',start=False)
        for i in (a,b):self.engine.set_queue(i,'Work',0)
        self.app.refresh();self.root.update();self.app.group_combo.current(2);self.app.select_group()
        self.app.category_combo.current(1);self.app.select_category();self.assertEqual(self.app.tree.get_children(),(a,))
        self.app.toggle_language();self.root.update();self.assertEqual(self.app.tree.get_children(),(a,))
        self.app.toggle_language();self.root.update();self.app.group_action_button.invoke();self.root.update()
        w=next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel));self.assertEqual(w.title(),'Group actions')
        with patch('flowdown.app.messagebox.askyesno',return_value=False):
            next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Resume group').invoke()
        self.assertEqual(self.server.requested,[])
        with patch('flowdown.app.messagebox.askyesno',return_value=True):
            next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Resume group').invoke()
        self.wait(lambda:all(r['state']=='completed' for r in self.engine.list()),timeout=10)
        self.assertEqual((self.folder/'a.pdf').read_bytes(),DATA);self.assertEqual((self.folder/'b.zip').read_bytes(),DATA)
        self.assertTrue(any('Commands issued: 2' in x.cget('text') for x in descendants(w) if isinstance(x,ttk.Label)))

    def test_update_check_opens_github_only_with_consent(self):
        from unittest.mock import patch

        from flowdown.updates import select_release
        release = select_release(
            [{'tag_name': 'v0.9.1-beta.1', 'draft': False, 'prerelease': True}],
            '0.9.0', preview=True,
        )
        with (
            patch('flowdown.app.check_release', return_value=release),
            patch('flowdown.app.messagebox.askyesno', side_effect=(False, True)) as prompt,
            patch('flowdown.app.webbrowser.open_new_tab') as open_release,
        ):
            self.app.check_updates()
            self.wait(lambda: not self.app.update_pending)
            self.assertEqual(prompt.call_count, 1)
            open_release.assert_not_called()
            self.app.check_updates(interactive=False)
            self.wait(lambda: not self.app.update_pending)
            self.assertEqual(prompt.call_count, 2)
            open_release.assert_called_once_with(release.url)

    def test_vault_dialog_requires_explicit_save_and_forget(self):
        from test_vault import MemoryKeyring

        self.engine.vault._backend = MemoryKeyring()
        source = self.base + '/file?token=fixture'
        download_id = self.engine.add(source, self.folder/'vault.zip', start=False)
        self.app.selected = download_id
        self.app.refresh()
        self.app.vault_dialog()
        self.root.update()
        dialog = next(w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel))
        buttons = {x.cget('text'): x for x in descendants(dialog) if isinstance(x, ttk.Button)}
        self.assertIsNone(self.engine.vault.read(download_id))
        buttons['Save current URL'].invoke()
        self.assertEqual(self.engine.vault.read(download_id), source)
        buttons['Forget saved URL'].invoke()
        self.assertIsNone(self.engine.vault.read(download_id))
        self.assertEqual(self.server.requested, [])
        self.assertEqual(self.engine._get(download_id)['state'], 'paused')

    def test_refresh_reuses_unchanged_rows_and_preserves_selection(self):
        from unittest.mock import patch

        first = self.engine.add(self.base+'/file', self.folder/'first.zip', start=False)
        second = self.engine.add(self.base+'/file', self.folder/'second.zip', start=False)
        self.app.selected = first
        self.app.refresh()
        self.root.update()
        order = self.app.tree.get_children()
        with (
            patch.object(self.app.tree, 'item', wraps=self.app.tree.item) as update_item,
            patch.object(self.app.tree, 'set_children', wraps=self.app.tree.set_children) as reorder,
        ):
            self.app.refresh()
            update_item.assert_not_called()
            reorder.assert_not_called()
            self.engine.schedule(second, time.time() + 60)
            self.app.refresh()
            self.assertEqual(update_item.call_args.args, (second,))
            self.assertEqual(update_item.call_count, 1)
            self.assertEqual(self.app.tree.get_children(), order)
            self.assertEqual(self.app.tree.selection(), (first,))

    def test_fit_table_and_selection_totals(self):
        keys = []
        for i in range(2):
            key = self.engine.add(self.base+'/file', self.folder/f'{i}.zip', start=False)
            self.engine._set(key, total=1024, downloaded=i*512)
            keys.append(key)
        self.app.refresh()
        self.root.update()
        tree = self.app.tree
        tree.selection_set(*keys)
        self.root.update()
        self.assertAlmostEqual(float(self.app.bar['value']),25)
        self.app.layout_button.invoke()
        self.assertEqual(len(tree['displaycolumns']),13)
        self.app.sort_by('saved_in')
        self.app.layout_button.invoke()
        self.root.update()
        self.assertIsNone(self.app.sort_column)
        self.assertEqual(set(tree.selection()),set(keys))
        tree.selection_set(keys[1])
        self.root.update()
        self.assertEqual(self.app.summary['text'],self.app.summary_text)
        self.app.search.set('1.zip')
        self.app.refresh()
        self.assertEqual(float(self.app.total_bar['value']),50)
        self.engine._set(keys[1], total=None)
        self.app.refresh()
        self.assertIn('Unknown total size',self.app.totals['text'])
        self.assertEqual(float(self.app.total_bar['value']),0)
        self.assertFalse(self.app.hscroll.winfo_manager())
        for width in (1000,1240,1000):
            self.root.geometry(f'{width}x650')
            self.root.update()
            last = tree['displaycolumns'][-1]
            x, _, w, _ = tree.bbox(keys[1], last)
            self.assertLessEqual(x+w, tree.winfo_width())
            self.assertIn('speed',tree['displaycolumns'])

    def test_compact_layout_detail_and_navigation(self):
        self.root.geometry('1000x650');self.root.update()
        for lang in ('en','vi'):
            if self.app.lang!=lang:self.app.toggle_language();self.root.update()
            self.assertGreaterEqual(self.app.detail_panel.winfo_width(),245)
            for x in (self.app.language_button,self.app.side_version,self.app.category_combo,self.app.group_combo,self.app.group_action_button,*self.app.buttons.values()):
                with self.subTest(language=lang, widget=str(x), kind=x.winfo_class()):
                    self.assertTrue(x.winfo_ismapped())
                    self.assertGreater(x.winfo_width(), 1)
                    self.assertGreater(x.winfo_height(), 15)
                self.assertLessEqual(x.winfo_rootx()+x.winfo_width(),self.root.winfo_rootx()+self.root.winfo_width())
                self.assertLessEqual(x.winfo_rooty()+x.winfo_height(),self.root.winfo_rooty()+self.root.winfo_height())

    def test_rules_and_duplicate_consent(self):
        from flowdown.rule_editor import open_rules
        w = open_rules(self.app)
        entries = [x for x in descendants(w) if type(x) is ttk.Entry]
        entries[1].insert(0,'zip')
        entries[2].insert(0,'Work')
        next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')=='Save').invoke()
        url = self.base+'/a.zip'
        self.engine.add(url, self.folder/'one.zip', start=False)
        self.app.add_dialog(initial_url=url)
        self.root.update()
        w = next(x for x in self.root.winfo_children() if isinstance(x,tk.Toplevel))
        entries = [x for x in descendants(w) if type(x) is ttk.Entry]
        self.assertEqual(Path(entries[1].get()).parent.name,'Work')
        entries[1].delete(0,'end')
        entries[1].insert(0,str(self.folder/'copy.zip'))
        button = next(x for x in descendants(w) if isinstance(x,ttk.Button) and x.cget('text')==self.app.t('queue'))
        button.invoke()
        self.assertEqual(len(self.engine.list()),1)
        for x in descendants(w):
            if isinstance(x,ttk.Checkbutton):
                x.invoke()
        button.invoke()
        self.assertEqual(len(self.engine.list()),2)
        self.assertTrue(next(r for r in self.engine.list() if r['name']=='copy.zip')['balance'])
        self.assertFalse(self.server.requested)
