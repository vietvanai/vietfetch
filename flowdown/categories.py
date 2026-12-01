"""Presentation-only filename classification; never moves or opens files."""
from pathlib import Path

CATEGORIES = {
    'documents': frozenset('pdf doc docx xls xlsx ppt pptx odt ods odp txt rtf csv md epub'.split()),
    'images': frozenset('jpg jpeg png webp gif bmp svg ico tiff tif heic avif'.split()),
    'video': frozenset('mp4 mkv mov avi webm m4v mpg mpeg wmv'.split()),
    'audio': frozenset('mp3 wav m4a aac flac ogg opus aiff'.split()),
    'archives': frozenset('zip rar 7z tar gz bz2 xz tgz tbz2 zst'.split()),
    'applications': frozenset('exe msi msix dmg pkg appimage deb rpm apk'.split()),
    'other': frozenset(),
}

def category_for(filename):
    suffix = Path(filename).suffix.casefold().lstrip('.')
    return next((key for key,values in CATEGORIES.items() if suffix in values), 'other')
