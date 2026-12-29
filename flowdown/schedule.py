"""Explicit-offset scheduling for one-time and recurring downloads."""
from datetime import datetime, timedelta
import math
import re


def parse_time(value: str) -> float:
    """Require a full ISO timestamp with explicit UTC offset (no DST ambiguity)."""
    value = value.strip()
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:\d{2})', value):
        raise ValueError('Use YYYY-MM-DD HH:MM+07:00 or ISO 8601 with an explicit UTC offset.')
    if value[-1] != 'Z' and (int(value[-5:-3]) >= 24 or int(value[-2:]) >= 60):
        raise ValueError('Invalid time-zone offset.')
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.utcoffset() is None: raise ValueError('An explicit time-zone offset is required.')
    return t.timestamp()


def format_time(value):
    if value is None: return ''
    return datetime.fromtimestamp(value).astimezone().isoformat(sep=' ', timespec='seconds')


def suggested_start():
    return format_time((datetime.now().astimezone() + timedelta(minutes=5)).timestamp())


def validate_window(start, end, now):
    if not math.isfinite(start) or start <= now:
        raise ValueError('Start must be in the future.')
    if end is not None and (not math.isfinite(end) or end <= start):
        raise ValueError('Stop must be later than start.')
    # Make sure the UI can represent the values on all platforms.
    format_time(start)
    format_time(end)


def next_window(start, end, repeat_days, now):
    """Advance in fixed UTC-offset days, skipping missed starts."""
    if repeat_days not in (1, 7):
        raise ValueError('Choose daily or weekly recurrence.')
    period = repeat_days * 86400
    steps = max(1, math.floor((now - start) / period) + 1)
    shift = steps * period
    return start + shift, None if end is None else end + shift
