"""Preview bounded batches; no file or network actions."""
import re
from pathlib import Path
from .engine import validate_url, suggested_name, DownloadError

MAX_BATCH = 100

def expand_urls(text):
    result=[]
    for line in text.splitlines():
        line=line.strip()
        if not line: continue
        matches=list(re.finditer(r'\[(\d{1,8})-(\d{1,8})\]',line))
        if len(matches)>1: raise DownloadError('Only one numbered range per URL is supported.')
        if matches:
            m=matches[0]; a,b=map(int,m.groups())
            if not a<=b or b-a+1>MAX_BATCH: raise DownloadError('Numbered range must contain 1-100 URLs.')
            width=max(map(len,m.groups())) if any(x.startswith('0') for x in m.groups()) else 0
            lines=[line[:m.start()]+str(i).zfill(width)+line[m.end():] for i in range(a,b+1)]
        else: lines=[line]
        for url in lines:
            url=validate_url(url)
            if url not in result: result.append(url)
            if len(result)>MAX_BATCH: raise DownloadError('A batch is limited to 100 unique URLs.')
    if not result: raise DownloadError('Enter at least one URL.')
    return result

def preview_batch(text,folder,reserved=()):
    root=Path(folder).expanduser().resolve()
    if not root.is_dir(): raise DownloadError('Choose an existing destination folder.')
    # Resolve folder aliases like Engine.add while keeping the filename intact.
    used = set()
    folders = {}
    for target in map(Path, reserved):
        parent = target.parent
        if parent not in folders:
            folders[parent] = parent.expanduser().resolve()
        used.add(str(folders[parent] / target.name).casefold())
    result=[]
    for url in expand_urls(text):
        name=suggested_name(url); p=root/name; i=1
        while p.exists() or p.is_symlink() or str(p).casefold() in used:
            i+=1
            suffix=Path(name).suffix; stem=Path(name).stem[:max(1,145-len(suffix))]
            p=root/f'{stem} ({i}){suffix}'
        used.add(str(p).casefold()); result.append((url,p))
    return result
