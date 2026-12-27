"""Store an explicitly saved download source in the operating system vault."""
import sys


class VaultUnavailable(ValueError):
    pass


class SourceVault:
    def __init__(self):
        self._backend = None

    @property
    def backend(self):
        if self._backend is None:
            if sys.platform == 'win32':
                from keyring.backends.Windows import WinVaultKeyring
                self._backend = WinVaultKeyring()
            elif sys.platform == 'darwin':
                from keyring.backends.macOS import Keyring
                self._backend = Keyring()
            elif sys.platform.startswith('linux'):
                from keyring.backends.SecretService import Keyring
                self._backend = Keyring()
            else:
                raise VaultUnavailable('The protected source vault is unavailable on this platform.')
        return self._backend

    def read(self, download_id):
        try:
            return self.backend.get_password(f'VietFetch.Source.{download_id}', 'Download URL')
        except Exception:
            raise VaultUnavailable('Could not read the operating system vault.') from None

    def save(self, download_id, url):
        try:
            self.backend.set_password(f'VietFetch.Source.{download_id}', 'Download URL', url)
        except Exception:
            raise VaultUnavailable('Could not save to the operating system vault.') from None

    def delete(self, download_id):
        try:
            service = f'VietFetch.Source.{download_id}'
            backend = self.backend
            if backend.get_password(service, 'Download URL') is not None:
                backend.delete_password(service, 'Download URL')
        except Exception:
            raise VaultUnavailable('Could not remove the saved source from the operating system vault.') from None
