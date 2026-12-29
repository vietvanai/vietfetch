"""Small monochrome toolbar icons, using only Tk."""
import tkinter as tk
from tkinter import ttk

PATHS = {
    'resume': [[(6,3),(18,10),(6,17),(6,3)]],
    'pause': [[(6,4),(6,16)],[(13,4),(13,16)]],
    'monitor': [[(2,3),(17,3),(17,15),(2,15),(2,3)],[(6,18),(13,18)],
                [(5,10),(7,10),(9,6),(11,12),(13,9),(15,9)]],
    'refresh': [[(16,8),(15,5),(11,3),(7,3),(3,7)],[(16,3),(16,8),(11,8)],
                [(3,11),(4,14),(8,16),(12,16),(16,12)],[(3,16),(3,11),(8,11)]],
    'schedule': [[(6,2),(13,2),(17,6),(17,13),(13,17),(6,17),(2,13),(2,6),(6,2)],
                 [(9,5),(9,10),(12,12)]],
    'queue_edit': [[(2,y),(3,y)] for y in (4,9,14)] + [[(7,y),(17,y)] for y in (4,9,14)],
    'folder': [[(2,16),(2,4),(8,4),(10,6),(17,6),(17,16),(2,16)],[(2,9),(17,9)]],
    'remove': [[(3,5),(16,5)],[(7,2),(12,2)],[(5,5),(6,17),(13,17),(14,5)],
               [(9,8),(9,14)]],
}


def icon(master, key, color):
    image = tk.PhotoImage(master=master, width=20, height=20)
    for path in PATHS[key]:
        for (x0, y0), (x1, y1) in zip(path, path[1:]):
            steps = max(abs(x1-x0), abs(y1-y0))
            for i in range(steps+1):
                x = round(x0 + (x1-x0)*i/steps)
                y = round(y0 + (y1-y0)*i/steps)
                image.put(color, to=(x,y,x+2,y+2))
    return image


def build_toolbar(app, parent):
    bar = ttk.Frame(parent)
    bar.pack(fill='x', pady=(0, 12))
    app.buttons = {}
    app.icons = {}
    commands = {
        'resume': app.resume, 'pause': app.pause, 'monitor': app.open_monitor,
        'refresh': app.refresh_link, 'schedule': app.schedule_dialog,
        'queue_edit': app.queue_dialog, 'folder': app.show_folder, 'remove': app.remove,
    }
    for i, (key, command) in enumerate(commands.items()):
        bar.columnconfigure(i, weight=1, uniform='tools')
        palette = ('#238754','#BC630D','#2471C3','#8653BE','#0C8096','#525DBE','#B2790A',app.c['danger'])
        if app.theme == 'dark':
            palette = ('#71DEA2','#FFB865','#75BBFF','#C8A0FF','#62DCEB','#A1ADFF','#FFCE70',app.c['danger'])
        color = palette[i]
        normal = icon(bar, key, color)
        disabled = icon(bar, key, app.c['muted'])
        app.icons[key] = normal, disabled
        button = ttk.Button(bar, text=app.t(key), image=(normal, 'disabled', disabled),
                            compound='top', command=command, style='Tool.TButton')
        button.grid(row=0, column=i, sticky='nsew', padx=2)
        app.buttons[key] = button
