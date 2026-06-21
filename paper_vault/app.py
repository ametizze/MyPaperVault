"""The PaperVault Textual application.

The :class:`PaperVaultApp` owns the runtime state that screens share:

    * the vault file path,
    * the decrypted in-memory :class:`~paper_vault.models.Vault`,
    * the master password (kept in memory only, never written to disk),
    * a "dirty" flag tracking unsaved changes.

Screen classes live in :mod:`paper_vault.ui.screens`. They call back into the
methods defined here to load, save and mutate the vault.
"""

from __future__ import annotations

from pathlib import Path

from textual.app import App

from .models import Vault
from .storage import (
    CryptoError,
    StorageError,
    load_vault,
    save_vault,
    vault_exists,
)
from .ui.screens import UnlockScreen


class PaperVaultApp(App):
    """Local encrypted terminal password manager."""

    TITLE = "PaperVault PX1"
    SUB_TITLE = "Local encrypted terminal password manager"
    CSS_PATH = "ui/styles.tcss"

    def __init__(self, vault_path: str) -> None:
        super().__init__()
        self.vault_path: str = vault_path
        self.vault: Vault | None = None
        self._master_password: str | None = None
        self.dirty: bool = False

    # --- lifecycle ---------------------------------------------------------
    def on_mount(self) -> None:
        self.push_screen(UnlockScreen())

    # --- vault state -------------------------------------------------------
    @property
    def master_password(self) -> str:
        if self._master_password is None:
            raise RuntimeError("Vault is locked; no master password available.")
        return self._master_password

    def file_exists(self, path: str) -> bool:
        return vault_exists(path)

    def create_vault(self, path: str, password: str) -> None:
        """Create a brand-new empty vault and persist it.

        Raises :class:`StorageError` on write failure.
        """
        if not password:
            raise StorageError("Master password must not be empty.")
        vault = Vault()
        save_vault(path, vault, password)
        self.vault_path = path
        self.vault = vault
        self._master_password = password
        self.dirty = False

    def unlock_vault(self, path: str, password: str) -> None:
        """Load and decrypt an existing vault.

        Raises :class:`StorageError` / :class:`CryptoError` on failure.
        """
        vault = load_vault(path, password)  # may raise CryptoError / StorageError
        self.vault_path = path
        self.vault = vault
        self._master_password = password
        self.dirty = False

    def save(self) -> None:
        """Persist the current in-memory vault to disk."""
        if self.vault is None or self._master_password is None:
            raise StorageError("No vault is open.")
        save_vault(self.vault_path, self.vault, self._master_password)
        self.dirty = False

    def mark_dirty(self) -> None:
        self.dirty = True

    @property
    def vault_display_path(self) -> str:
        try:
            return str(Path(self.vault_path).expanduser())
        except Exception:
            return self.vault_path


# Re-export commonly needed error types for screens.
__all__ = ["PaperVaultApp", "StorageError", "CryptoError"]
