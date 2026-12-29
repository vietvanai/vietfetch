"""Reorder waiting items by stable IDs. The engine rechecks eligibility on drop."""
import sqlite3
from tkinter import ttk
import tkinter as tk


def bind_drag(tree, enabled, move):
    start = []
    marker = tk.Frame(tree,bg='#16AE9F',height=3)
    def press(e):
        start.clear()
        key = tree.identify_row(e.y)
        if key and enabled() and tree.identify_region(e.x,e.y)=='cell':
            start.append(key)
    def drag(e):
        if not start:
            return
        if e.y<28:
            tree.yview_scroll(-1,'units')
        elif e.y>tree.winfo_height()-12:
            tree.yview_scroll(1,'units')
        key = tree.identify_row(e.y)
        if not key or key==start[0] or not tree.exists(start[0]):
            marker.place_forget()
            return 'break'
        box = tree.bbox(key)
        if box:
            _, y, _, h = box
            marker.place(x=0,y=y+(h-3 if tree.index(key)>tree.index(start[0]) else 0),relwidth=1)
        return 'break'
    def release(e):
        marker.place_forget()
        if start:
            source = start.pop()
            target = tree.identify_row(e.y)
            if enabled() and 0<=e.x<tree.winfo_width() and target and source!=target:
                move(source,target)
    tree.bind('<ButtonPress-1>',press,add='+')
    tree.bind('<B1-Motion>',drag,add='+')
    tree.bind('<ButtonRelease-1>',release,add='+')


def reorder(app,source,target):
    try:
        if app.engine.move_queued(source,target):
            app.refresh()
            return True
    except sqlite3.Error:
        pass
    return False


def queue_window(app, order, human):
    vi = app.lang=='vi'
    title = 'Thứ tự tải' if vi else 'Queue order'
    win = app.dialog(title,730,490)
    win.minsize(670,420)
    frame = ttk.Frame(win,padding=20)
    frame.pack(fill='both',expand=True)
    ttk.Label(frame,text=title,style='Heading.TLabel').pack(anchor='w')
    help_text = ('Kéo thả các tệp cùng mức ưu tiên. Tệp đang tải và lịch hẹn không bị thay đổi.' if vi else
                 'Drag waiting files of equal priority. Active and scheduled transfers are unaffected.')
    ttk.Label(frame,text=help_text,style='Muted.TLabel',wraplength=620).pack(anchor='w',pady=(4,14))
    actions = ttk.Frame(frame)
    actions.pack(fill='x',side='bottom',pady=(12,0))
    ttk.Button(actions,text=app.t('close'),command=win.destroy).pack(side='right')
    status = ttk.Label(frame,style='Muted.TLabel')
    status.pack(side='bottom',anchor='w',pady=(8,0))
    table = ttk.Frame(frame)
    table.pack(fill='both',expand=True)
    tree = win.queue_tree = ttk.Treeview(table,columns=('index','file','priority','group_col','size'),
                                         show='headings',selectmode='browse',height=6)
    for k,w in zip(tree['columns'],(56,230,115,128,100)):
        tree.heading(k,text='#' if k=='index' else app.t(k))
        tree.column(k,width=w,stretch=k=='file',anchor='w' if k in ('file','group_col') else 'center')
    scroll = ttk.Scrollbar(table,command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y')
    tree.pack(side='left',fill='both',expand=True)
    tree.tag_configure('high',foreground=app.c['primary'])
    tree.tag_configure('low',foreground=app.c['muted'])
    def update(selected=None):
        selected = selected or next(iter(tree.selection()),None)
        rows = order([r for r in app.current.values() if r['state']=='queued'],'queued')
        keys = tuple(r['id'] for r in rows)
        stale = set(tree.get_children())-set(keys)
        if stale:
            tree.delete(*stale)
        for i,row in enumerate(rows,1):
            key = row['id']
            tag = ('low','normal','high')[row['priority']+1]
            values = (f'{i:02}',row['name'],app.t(tag),row['queue_name'] or app.t('ungrouped'),human(row['total']))
            if not tree.exists(key):
                tree.insert('','end',iid=key,values=values,tags=(tag,))
            else:
                tree.item(key,values=values,tags=(tag,))
        if tree.get_children()!=keys:
            tree.set_children('',*keys)
        if keys:
            tree.selection_set(selected if selected in keys else keys[0])
        else:
            status.configure(text='Không có tệp đang chờ.' if vi else 'No waiting downloads.')
    def move(src,dst):
        ok = reorder(app,src,dst)
        if not ok:
            app.refresh()
        update(src)
        if tree.exists(src):
            tree.see(src)
        message = ('Đã lưu thứ tự tải.' if vi else 'Order saved.') if ok else (
            'Chỉ di chuyển tệp đang chờ cùng mức ưu tiên.' if vi else 'Move only waiting items of equal priority.')
        status.configure(text=message,foreground=app.c['primary' if ok else 'danger'])
    def step(offset):
        if tree.selection():
            src = tree.selection()[0]
            pos = tree.index(src)+offset
            keys = tree.get_children()
            if 0<=pos<len(keys):
                move(src,keys[pos])
        return 'break'
    ttk.Button(actions,text='↑  Lên' if vi else '↑  Up',command=lambda:step(-1)).pack(side='left')
    ttk.Button(actions,text='↓  Xuống' if vi else '↓  Down',command=lambda:step(1)).pack(side='left',padx=6)
    tree.bind('<Alt-Up>',lambda e:step(-1))
    tree.bind('<Alt-Down>',lambda e:step(1))
    bind_drag(tree,lambda:True,move)
    update()
    app.queue_render = update
    def forget(e):
        if e.widget is win:
            app.queue_render = None
    win.bind('<Destroy>',forget,add='+')
    return win
