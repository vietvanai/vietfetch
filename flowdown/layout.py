"""Validated, atomic desktop preferences. Never persist URLs or download names."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from tkinter import messagebox

COLUMNS = ('file','status','progress','speed','eta','size','received','saved_in',
           'created_on','priority','group_col','cap','scheduled_at')
DEFAULTS = dict(zip(COLUMNS,(210,138,150,104,88,108,110,158,165,115,120,120,210)))
MINIMUM = dict(zip(COLUMNS,(115,105,138,88,75,94,90,100,145,90,85,95,170)))


def restore(app):
    app.layout_path = Path(app.engine.data_dir)/'desktop-layout.json'
    app.preferred_order = ()
    app.widths = {}
    try:
        if app.layout_path.stat().st_size > 8192:
            return
        data = json.loads(app.layout_path.read_text(encoding='utf-8'))
        order = data['order']
        hidden = data['hidden']
        widths = data['widths']
        if not isinstance(order,list) or not isinstance(hidden,list) or not isinstance(widths,dict):
            return
        if order and (order[0]!='file' or sorted(order)!=sorted(COLUMNS)):
            return
        if not set(hidden).issubset(COLUMNS[1:]):
            return
        if any(k not in MINIMUM or type(v)!=int or not MINIMUM[k]<=v<=1200 for k,v in widths.items()):
            return
        if type(data['full'])!=bool or type(data['details'])!=bool:
            return
        app.preferred_order = tuple(order)
        app.hidden_columns = set(hidden)
        app.widths = widths
        app.full_table, app.show_details = data['full'], data['details']
    except (OSError, TypeError, KeyError, ValueError, RecursionError):
        return


def save(app):
    data = dict(order=app.preferred_order,hidden=sorted(app.hidden_columns),widths=app.widths,
                full=app.full_table,details=app.show_details)
    pending = None
    try:
        with NamedTemporaryFile(mode='w', dir=app.layout_path.parent, delete=False) as file:
            pending = Path(file.name)
            json.dump(data,file)
        os.replace(pending,app.layout_path)
        return True
    except OSError:
        if pending:
            try:
                pending.unlink(missing_ok=True)
            except OSError:
                pass
        return False


def remember(app):
    if not save(app):
        messagebox.showwarning('VietFetch', 'Không lưu được bố cục. Thay đổi chỉ áp dụng cho phiên này.'
                               if app.lang=='vi' else 'Layout could not be saved. Changes apply only to this session.',
                               parent=app.root)


def bind_resize(app):
    tree = app.tree
    drag = []
    def start(e):
        drag.clear()
        if tree.identify_region(e.x,e.y)=='separator':
            for key in tree['displaycolumns']:
                drag.append((key,tree.column(key,'width')))
    def finish(e):
        if not drag:
            return
        changed = False
        for key, old in drag:
            value = tree.column(key,'width')
            if value!=old and (key!='file' or app.full_table):
                app.widths[key] = min(1200,max(MINIMUM[key],value))
                changed = True
        drag.clear()
        if changed:
            app.fit_columns()
            remember(app)
    tree.bind('<ButtonPress-1>',start,add='+')
    tree.bind('<ButtonRelease-1>',finish,add='+')
