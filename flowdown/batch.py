"""Preview bounded batches; no file or network actions."""
import re
from pathlib import Path
from .filing import destination
from .categories import category_for
from .engine import validate_url, suggested_name, DownloadError, source_key

MAX_BATCH = 100

def expand_urls(text, literal=False):
    result=[]
    seen=set()
    for line in text.splitlines():
        line=line.strip()
        if not line: continue
        matches=[] if literal else list(re.finditer(r'\[(\d{1,8})-(\d{1,8})\]',line))
        if len(matches)>1: raise DownloadError('Only one numbered range per URL is supported.')
        if matches:
            m=matches[0]; a,b=map(int,m.groups())
            if not a<=b or b-a+1>MAX_BATCH: raise DownloadError('Numbered range must contain 1-100 URLs.')
            width=max(map(len,m.groups())) if any(x.startswith('0') for x in m.groups()) else 0
            lines=[line[:m.start()]+str(i).zfill(width)+line[m.end():] for i in range(a,b+1)]
        else: lines=[line]
        for url in lines:
            url=validate_url(url)
            key=source_key(url)
            if key not in seen:
                seen.add(key)
                result.append(url)
            if len(result)>MAX_BATCH: raise DownloadError('A batch is limited to 100 unique URLs.')
    if not result: raise DownloadError('Enter at least one URL.')
    return result

FOLDERS = dict(documents='Tài liệu', images='Hình ảnh', video='Video', audio='Âm thanh',
               archives='Tệp nén', applications='Ứng dụng', other='Khác')


def category_dir(root, filename, create=False, *, url="", rules=()):
    root = Path(root).expanduser().resolve()
    folder = root / destination(rules, url, filename, FOLDERS[category_for(filename)])
    if folder.is_symlink() or folder.resolve() != folder or (folder.exists() and not folder.is_dir()):
        raise DownloadError('Choose an existing destination folder.')
    if create:
        folder.mkdir(exist_ok=True)
        if folder.is_symlink() or folder.resolve() != folder:
            raise DownloadError('Choose an existing destination folder.')
    return folder


def available_path(parent, name, used):
    candidate = parent / name
    i = 1
    while candidate.exists() or candidate.is_symlink() or str(candidate).casefold() in used:
        i += 1
        suffix = Path(name).suffix
        stem = Path(name).stem[:max(1,145-len(suffix))]
        candidate = parent / f'{stem} ({i}){suffix}'
    return candidate


def preview_batch(text,folder,reserved=(),organized=False, literal=False, rules=(), skip=None):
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
    for url in expand_urls(text, literal):
        if skip and skip(url): continue
        name=suggested_name(url)
        parent = category_dir(root, name, url=url, rules=rules) if organized else root
        p = available_path(parent, name, used)
        used.add(str(p).casefold()); result.append((url,p))
    return result
