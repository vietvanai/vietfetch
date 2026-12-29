"""Local traffic counters. All mutation runs under Engine.lock."""
from collections import defaultdict
from datetime import datetime, timedelta
from calendar import monthrange
import sqlite3
import time


class Traffic:
    """Measure aggregate payload per active second, including re-transfers."""
    def __init__(self, db):
        self.db = db
        db.execute('''CREATE TABLE IF NOT EXISTS traffic_hourly(
             hour TEXT PRIMARY KEY, bytes INTEGER NOT NULL, seconds INTEGER NOT NULL,
             peak INTEGER NOT NULL, files INTEGER NOT NULL)''')
        self.pending = defaultdict(lambda:[0,0,0,0])
        self.second = None
        self.current = 0
        self.last_flush = time.monotonic()
        self.warning = False

    def receive(self, count, now=None):
        if count<=0:
            return
        stamp = int(time.time() if now is None else now)
        if stamp!=self.second:
            self.second = stamp
            self.current = 0
            self.hour = datetime.fromtimestamp(stamp).strftime('%Y-%m-%d %H')
        values = self.pending[self.hour]
        if not self.current:
            values[1] += 1
        self.current += count
        values[0] += count
        values[2] = max(values[2], self.current)

    def completed(self):
        self.pending[datetime.now().strftime('%Y-%m-%d %H')][3] += 1

    def flush(self, force=False):
        now = time.monotonic()
        if not self.pending or not force and now-self.last_flush<10:
            return
        self.last_flush = now
        try:
            with self.db:
                self.db.executemany('''INSERT INTO traffic_hourly VALUES(?,?,?,?,?)
                    ON CONFLICT(hour) DO UPDATE SET bytes=bytes+excluded.bytes,
                    seconds=seconds+excluded.seconds,peak=max(peak,excluded.peak),
                    files=files+excluded.files''',[(k,*v) for k,v in self.pending.items()])
        except sqlite3.Error:
            # Analytics must never interrupt publication or scheduling.
            self.warning = True
            return
        self.pending.clear()
        self.warning = False

    def report(self, period, day):
        if period=='day':
            keys = [(day.strftime('%Y-%m-%d')+f' {h:02}',f'{h:02}') for h in range(24)]
        else:
            if period=='week':
                start, count = day-timedelta(days=day.weekday()),7
            elif period=='month':
                start, count = day.replace(day=1),monthrange(day.year,day.month)[1]
            else:
                raise ValueError(period)
            dates = [start+timedelta(days=i) for i in range(count)]
            keys = [(d.isoformat(),d.strftime('%d/%m' if period=='week' else '%d')) for d in dates]
        first, last = keys[0][0],keys[-1][0]
        data = {k:[0,0,0,0] for k,_ in keys}
        def add(hour,values):
            dest = data.get(hour[:len(first)])
            if dest is not None:
                dest[0] += values[0]
                dest[1] += values[1]
                dest[2] = max(dest[2],values[2])
                dest[3] += values[3]
        for hour,*values in self.db.execute('SELECT * FROM traffic_hourly WHERE hour>=? AND hour<=?',(first,last+' 23')):
            add(hour,values)
        for hour,values in self.pending.items():
            add(hour,values)
        return [(label,*data[k]) for k,label in keys],self.warning
