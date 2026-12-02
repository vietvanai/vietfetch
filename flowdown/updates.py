"""Discover published VietFetch versions using the project's GitHub feed."""
from dataclasses import dataclass
import json
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener

RELEASES_API = 'https://api.github.com/repos/vietvanai/vietfetch/releases?per_page=20'
RELEASE_PAGE = 'https://github.com/vietvanai/vietfetch/releases/tag/'
TAG = re.compile(r'v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-beta\.(0|[1-9][0-9]*))?')
MAX_RESPONSE = 512 * 1024


@dataclass(frozen=True)
class Release:
    tag: str
    version: tuple[int, int, int, bool, int]

    @property
    def url(self):
        return RELEASE_PAGE + self.tag


def parse_version(tag):
    if not isinstance(tag, str) or len(tag) > 48:
        return None
    match = TAG.fullmatch(tag)
    if not match:
        return None
    major, minor, patch, beta = match.groups()
    return int(major), int(minor), int(patch), beta is None, int(beta or 0)


def select_release(entries, current_version, preview):
    if not isinstance(entries, list):
        raise ValueError('Invalid VietFetch release response.')
    current = parse_version(current_version)
    if current is None:
        raise ValueError('Invalid installed VietFetch version.')
    best = None
    for entry in entries:
        if not isinstance(entry, dict) or entry.get('draft') is not False:
            continue
        tag = entry.get('tag_name')
        version = parse_version(tag)
        if version is None:
            continue
        prerelease = not version[3]
        if entry.get('prerelease') is not prerelease or (prerelease and not preview):
            continue
        if version > current and (best is None or version > best.version):
            best = Release(tag, version)
    return best


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def check_release(current_version, *, preview=False):
    request = Request(RELEASES_API, headers={
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'VietFetch update check',
    })
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError('Release response is too large.')
    return select_release(json.loads(raw), current_version, preview)
