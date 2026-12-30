"""Compare the current public catalogue locally, without another request."""
from tkinter import ttk
from . import video


def rows_for(info):
    # The engine accepts standard ceilings. Keep exactly the first variant that
    # would be selected for each ceiling, including portrait/nonstandard frames.
    rows = {}
    for variant in sorted(info.variants, key=lambda v: v.height, reverse=True):
        ceiling = next((h for h in video.HEIGHTS if 0 < variant.height <= h), None)
        if ceiling:
            rows.setdefault(ceiling, variant)
    return rows


def best_under(rows, mib):
    """Exclude unknown estimates under a budget. Never assume zero bytes."""
    return next((h for h, variant in rows.items() if variant.size and
                 0 < variant.size <= mib * 1024**2), None)


def compare(quality):
    if not quality.info or quality.lookup is not None:
        return
    from .app import human
    app, vi = quality.app, quality.vi
    owner = quality.panel.winfo_toplevel()
    info, key = quality.info, quality.key
    rows = rows_for(info)
    win = app.dialog('So sánh chất lượng' if vi else 'Compare quality', 688, 486)
    win.transient(owner)
    win.minsize(638, 455)
    frame = ttk.Frame(win, padding=(20,16))
    frame.pack(fill='both', expand=True)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(3, weight=1)
    ttk.Label(frame,text='Chọn chất lượng video' if vi else 'Select video quality',
              font=('TkDefaultFont',15,'bold')).grid(row=0,column=0,sticky='w')
    ttk.Label(frame,text=info.title,width=1,style='Muted.TLabel').grid(
        row=1,column=0,sticky='ew',pady=(4,14))
    strip=ttk.Frame(frame,style='Panel.TFrame',padding=(12,9))
    strip.grid(row=2,column=0,sticky='ew',pady=(0,10))
    ttk.Label(strip,text='Dung lượng mong muốn' if vi else 'Preferred size',
              style='Panel.TLabel').pack(side='left')
    limits=(0,25,50,100,250,500,1024)
    budget=win.budget=ttk.Combobox(strip,state='readonly',width=16,values=[
        'Không giới hạn' if vi else 'No limit', *[f'≤ {n} MiB' for n in limits[1:]]])
    budget.current(0)
    budget.pack(side='right')
    box=ttk.Frame(frame)
    box.grid(row=3,column=0,sticky='nsew')
    grid=win.formats=ttk.Treeview(box,show='headings',columns=('quality','size','audio','fit'),
                                  height=4,selectmode='browse')
    scroll=ttk.Scrollbar(box,orient='vertical',command=grid.yview)
    grid.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y')
    grid.pack(fill='both',expand=True)
    titles=('Độ phân giải','Ước tính','Âm thanh','So với mức chọn') if vi else (
        'Resolution','Estimate','Audio','Size preference')
    for col,title,width in zip(grid['columns'],titles,(125,130,180,160)):
        grid.heading(col,text=title,anchor='w')
        grid.column(col,width=width,minwidth=92,anchor='w')
    grid.tag_configure('match',foreground=app.c['primary'])
    grid.tag_configure('over',foreground=app.c['muted'])
    summary=win.summary=ttk.Label(frame,wraplength=590,style='Muted.TLabel',justify='left')
    summary.grid(row=4,column=0,sticky='ew',pady=(12,10))
    actions=ttk.Frame(frame)
    actions.grid(row=5,column=0,sticky='e')
    def close(event=None):
        win.destroy()
        if owner.winfo_exists():
            owner.grab_set()
            quality.choices.focus_set()
    def apply(event=None):
        if info is quality.info and key==quality.key and quality.lookup is None and grid.selection():
            h=int(grid.selection()[0])
            if qualifies(h):
                quality.choices.current(quality.values.index(h))
                quality.describe()
                close()
    ttk.Button(actions,text='Quay lại' if vi else 'Back',command=close).pack(side='left',padx=6)
    select=win.confirm=ttk.Button(actions,text='Chọn mức này' if vi else 'Use selection',
                                  command=apply,style='Primary.TButton')
    select.pack(side='left')
    def qualifies(h):
        n=limits[budget.current()]
        return not n or bool(rows[h].size and rows[h].size<=n*1024**2)
    def update(event=None):
        selected=grid.selection()
        h=int(selected[0]) if selected else None
        ok=bool(h and qualifies(h))
        select.configure(state='normal' if ok else 'disabled')
        if ok:
            variant=rows[h]
            title=f'{variant.height}p'
            if variant.size:
                title+='  ·  ≈ '+human(variant.size)
            msg=title+('   ·   Dung lượng sau khi ghép có thể thay đổi.' if vi else
                       '   ·   Final size may change after merging.')
        elif h:
            msg=('Chọn mức có dung lượng phù hợp hoặc đổi giới hạn.' if vi else
                 'Select a matching row or change your preferred size.')
        else:
            msg=('Chưa có mức phù hợp. Tăng giới hạn hoặc chọn Không giới hạn.' if vi else
                 'No match. Raise the limit or choose No limit.')
        summary.configure(text=msg,foreground=app.c['primary' if ok else 'danger'])
    def rebuild(event=None):
        n=limits[budget.current()]
        pick=best_under(rows,n) if n else (quality.height if quality.height in rows else next(iter(rows)))
        for item in grid.get_children():
            grid.delete(item)
        for h,v in rows.items():
            audio=('Ghép hình và tiếng' if vi else 'Merge tracks') if v.separate else (
                'Có sẵn' if vi else 'Included')
            size='≈ '+human(v.size) if v.size else ('Chưa rõ' if vi else 'Unknown')
            if n:
                fit=('Gợi ý' if vi else 'Suggested') if h==pick else (
                    ('Phù hợp' if vi else 'Fits') if qualifies(h) else (
                    ('Vượt mức' if vi else 'Over limit') if v.size else ('Chưa rõ' if vi else 'Unknown')))
            else:
                fit=('Đang chọn' if vi else 'Selected') if h==pick else '—'
            tag='match' if h==pick else ('over' if not qualifies(h) else 'normal')
            grid.insert('','end',iid=str(h),values=(str(v.height)+'p',size,audio,fit),tags=(tag,))
        if pick:
            grid.selection_set(str(pick))
            grid.focus(str(pick))
            grid.see(str(pick))
        update()
    budget.bind('<<ComboboxSelected>>',rebuild)
    grid.bind('<<TreeviewSelect>>',update)
    grid.bind('<Double-Button-1>',lambda e: apply() if grid.identify_row(e.y) else None)
    grid.bind('<Return>',apply)
    win.bind('<Escape>',close)
    win.protocol('WM_DELETE_WINDOW',close)
    win.close_compare=close
    rebuild()
    grid.focus_set()
    return win
