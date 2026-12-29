"""Edit an ordered list without changing the library until Save."""
import sqlite3
import tkinter as tk
from tkinter import ttk
from .filing import normalize


def open_rules(app):
    def tr(vi, en):
        return vi if app.lang == 'vi' else en

    win = app.dialog(app.t('rules'), 760, 580)
    win.minsize(710, 550)
    body = ttk.Frame(win, padding=20)
    body.pack(fill='both', expand=True)
    ttk.Label(body, text=app.t('rules'), style='Heading.TLabel').pack(anchor='w')
    ttk.Label(body, style='Muted.TLabel', wraplength=665, text=tr(
        'Áp dụng dòng khớp đầu tiên. Nếu không khớp, VietFetch phân loại theo loại tệp. Tệp đã lưu không bị di chuyển.',
        'First match wins. Other files use their file category. Existing files stay where they are.')).pack(anchor='w', pady=(4,12))
    rows = app.engine.folder_rules()
    grid = ttk.Frame(body)
    grid.pack(fill='x')
    names = [tr('Tên miền', 'Domain'), tr('Đuôi tệp', 'Extensions'), tr('Thư mục con', 'Subfolder')]
    fields = []
    for i, label in enumerate(names):
        grid.columnconfigure(i, weight=1, uniform='field')
        ttk.Label(grid, text=label).grid(row=0,column=i,sticky='w')
        entry = ttk.Entry(grid,width=15)
        entry.grid(row=1,column=i,sticky='ew',padx=(0,6),pady=4)
        fields.append(entry)
    help_text = tr('Ví dụ   example.org    ·    pdf, docx    ·    Công việc     —     Có thể bỏ trống tên miền hoặc đuôi tệp.',
                   'Example   example.org    ·    pdf, docx    ·    Work     —     Domain or extensions can be blank.')
    note = ttk.Label(body,text=help_text, style='Muted.TLabel', wraplength=660)
    note.pack(anchor='w',pady=(2,12))
    bottom = ttk.Frame(body)
    bottom.pack(side='bottom',fill='x',pady=(14,0))
    box = ttk.Frame(body)
    box.pack(fill='both',expand=True)
    view = ttk.Treeview(box,columns=('order','host','type','folder'),show='headings',selectmode='browse',height=5)
    for key,title,width in zip(view['columns'],['#',*names],[42,210,165,190]):
        view.heading(key,text=title)
        view.column(key,width=width,minwidth=36,stretch=key!='order')
    bar = ttk.Scrollbar(box,command=view.yview)
    view.configure(yscrollcommand=bar.set)
    bar.pack(side='right',fill='y')
    view.pack(fill='both',expand=True)

    def render(index=None):
        view.delete(*view.get_children())
        for i,row in enumerate(rows):
            view.insert('', 'end', iid=str(i), values=(i+1,*(v or '—' for v in row)))
        if index is not None:
            view.selection_set(str(index))
            view.see(str(index))

    def add():
        try:
            row = normalize(*(field.get() for field in fields))
            if any(r[:2] == row[:2] for r in rows):
                raise ValueError
        except ValueError:
            note.configure(text=tr('Kiểm tra điều kiện trùng, tên miền, đuôi tệp và tên thư mục con. Không nhập đường dẫn.',
                                   'Check for duplicate conditions, invalid domains, extensions or folder names. Do not enter paths.'),
                           foreground=app.c['danger'])
            return False
        rows.append(row)
        render(len(rows)-1)
        note.configure(text=help_text,foreground=app.c['muted'])
        for field in fields:
            field.delete(0,'end')
        return True

    def change(step):
        if not view.selection():
            return
        i = int(view.selection()[0])
        if not step:
            rows.pop(i)
            render(min(i,len(rows)-1) if rows else None)
        elif 0 <= i+step < len(rows):
            rows[i],rows[i+step] = rows[i+step],rows[i]
            render(i+step)

    def save():
        if any(f.get().strip() for f in fields) and not add():
            return
        try:
            app.engine.save_folder_rules(rows)
        except sqlite3.Error:
            note.configure(text=tr('Không thể lưu quy tắc.', 'Could not save rules.'),foreground=app.c['danger'])
            return
        win.destroy()

    ttk.Button(grid,text=tr('Thêm dòng','Add rule'),command=add).grid(row=1,column=3)
    for step,label in [( -1,tr('↑ Lên','↑ Up')), (1,tr('↓ Xuống','↓ Down')), (0,tr('Xóa dòng','Delete rule'))]:
        ttk.Button(bottom,text=label,command=lambda n=step: change(n)).pack(side='left',padx=(0,6))
    ttk.Button(bottom,text=app.t('save'),command=save,style='Primary.TButton').pack(side='right')
    ttk.Button(bottom,text=app.t('cancel'),command=win.destroy).pack(side='right',padx=6)
    render()
    return win
