"""Ordered, library-local rules. Only a single safe child folder can be selected."""
from urllib.parse import urlsplit, quote
import re
from .engine import suggested_name


def normalize(domain, suffixes, folder):
    domain = domain.strip().lower().removeprefix('*.').removesuffix('.')
    if domain:
        domain = domain.encode('idna').decode('ascii')
        if len(domain) > 253 or any(not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,62}', label)
                                    or label.endswith('-') for label in domain.split('.')):
            raise ValueError
    suffixes = [s.lower().removeprefix('*').removeprefix('.') for s in re.split(r'[,;\s]+',suffixes.strip()) if s]
    if not (domain or suffixes) or any(not re.fullmatch(r'[a-z0-9]+(?:[._-][a-z0-9]+)*',s) for s in suffixes):
        raise ValueError
    folder = folder.strip()
    if not folder or len(folder.encode()) > 180 or suggested_name('https://local/'+quote(folder,safe='')) != folder:
        raise ValueError
    return [domain, ', '.join(dict.fromkeys(suffixes)), folder]


def destination(rules, url, filename, fallback):
    host = (urlsplit(url).hostname or '').lower().rstrip('.').encode('idna').decode()
    for row in rules:
        domain, suffixes, folder = normalize(*row)
        if domain and host != domain and not host.endswith('.'+domain):
            continue
        if suffixes and not any(filename.casefold().endswith('.'+s) for s in suffixes.split(', ')):
            continue
        return folder
    return fallback
