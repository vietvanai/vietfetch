"""Build the project page using an explicit public asset list and no dependencies."""
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
ASSETS = (
    'branding/icons/favicon.svg',
    'branding/masters/horizontal-light.png',
    'docs/screenshots/vi-light.png',
    'docs/screenshots/en-dark.png',
    'docs/screenshots/segments.png',
)


def export(destination):
    html = (ROOT / 'site/index.html').read_text(encoding='utf-8')
    for asset in ASSETS:
        if not (ROOT / asset).is_file():
            raise FileNotFoundError(asset)
    destination.mkdir(parents=True, exist_ok=False)
    for asset in ASSETS:
        target = destination / asset
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / asset, target)
    # index.html lives at the top level on the static host.
    for prefix in ('branding/', 'docs/screenshots/'):
        html = html.replace('../' + prefix, './' + prefix)
    (destination / 'index.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python3 site/export.py NEW_DIRECTORY')
    export(Path(sys.argv[1]))
