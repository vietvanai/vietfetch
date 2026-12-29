"""Optional local Developer ID signing. No certificate import, uploads or publication."""
import os
import subprocess


def identity():
    name = os.environ.get('VIETFETCH_DEVELOPER_ID','').strip()
    if name and not name.startswith('Developer ID Application: '):
        raise ValueError('VIETFETCH_DEVELOPER_ID must be the full Developer ID Application identity in Keychain.')
    return name


def verify(target, name):
    subprocess.run(['codesign','--verify','--deep','--strict',str(target)],check=True)
    detail = subprocess.run(['codesign','-dvv',str(target)],check=True,text=True,capture_output=True)
    if 'Authority='+name not in detail.stderr.splitlines():
        raise RuntimeError('Unexpected signing authority for '+str(target))


def sign_disk_image(image, name):
    subprocess.run(['codesign','--sign',name,'--timestamp',str(image)],check=True)
    verify(image,name)
