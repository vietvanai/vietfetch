"""Stable user data location; do not rename the legacy library on upgrade."""
import os
import sys
from pathlib import Path


def app_data():
    if sys.platform == 'win32':
        return Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'FlowDown'
    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Application Support' / 'FlowDown'
    return Path(os.environ.get('XDG_DATA_HOME', str(Path.home() / '.local' / 'share'))) / 'FlowDown'
