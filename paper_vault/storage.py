"""Reading and writing the encrypted vault file.

The on-disk format is JSON, but all sensitive data lives inside the encrypted
``data`` field. The master password and the plaintext vault are never written
to disk.

File format::

    {
      "format": "PaperVault",
      "version": 1,
      "kdf": {
        "name": "argon2id",
        "time_cost": 3,
        "memory_cost": 65536,
        "parallelism": 4,
        "salt": "base64url"
      },
      "cipher": {
        "name": "aes-256-gcm",
        "nonce": "base64url"
      },
      "data": "base64url ciphertext"
    }

Saving is atomic: we write to a temporary file in the same directory and then
``os.replace`` it over the target, so a crash mid-write cannot corrupt an
existing vault.
"""

from __future__ import annotations

import base64
import json
import os
import tempfile
from pathlib import Path

from . import AAD, FORMAT_NAME, FORMAT_VERSION
from .crypto import (
    CryptoError,
    KdfParams,
    decrypt,
    derive_key,
    encrypt,
    generate_salt,
)
from .models import Vault

DEFAULT_VAULT_PATH = "./vault.pvault"


class StorageError(Exception):
    """Raised when a vault file is malformed or cannot be processed."""


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text.encode("ascii"))


def vault_exists(path: str | os.PathLike[str]) -> bool:
    """Return True if a vault file already exists at `path`."""
    return Path(path).is_file()


def serialize_vault(vault: Vault, password: str) -> dict:
    """Encrypt `vault` with `password` and build the on-disk file structure.

    A fresh salt and nonce are generated for every call.
    """
    params = KdfParams()
    salt = generate_salt()
    key = derive_key(password, salt, params)

    plaintext = json.dumps(vault.to_dict(), separators=(",", ":")).encode("utf-8")
    nonce, ciphertext = encrypt(key, plaintext, AAD)

    return {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "kdf": {
            "name": "argon2id",
            "time_cost": params.time_cost,
            "memory_cost": params.memory_cost,
            "parallelism": params.parallelism,
            "salt": _b64encode(salt),
        },
        "cipher": {
            "name": "aes-256-gcm",
            "nonce": _b64encode(nonce),
        },
        "data": _b64encode(ciphertext),
    }


def deserialize_vault(document: dict, password: str) -> Vault:
    """Decrypt the on-disk file structure `document` with `password`.

    Raises :class:`StorageError` for structural problems and
    :class:`~paper_vault.crypto.CryptoError` if authentication fails.
    """
    try:
        if document.get("format") != FORMAT_NAME:
            raise StorageError("Not a PaperVault file.")
        kdf = document["kdf"]
        cipher = document["cipher"]
        params = KdfParams(
            time_cost=int(kdf["time_cost"]),
            memory_cost=int(kdf["memory_cost"]),
            parallelism=int(kdf["parallelism"]),
        )
        salt = _b64decode(kdf["salt"])
        nonce = _b64decode(cipher["nonce"])
        ciphertext = _b64decode(document["data"])
    except (KeyError, ValueError, TypeError) as exc:
        raise StorageError("The vault file is malformed or corrupted.") from exc

    key = derive_key(password, salt, params)
    plaintext = decrypt(key, nonce, ciphertext, AAD)  # may raise CryptoError

    try:
        data = json.loads(plaintext.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:  # pragma: no cover - defensive
        raise StorageError("Decrypted vault content is not valid JSON.") from exc
    return Vault.from_dict(data)


def save_vault(path: str | os.PathLike[str], vault: Vault, password: str) -> None:
    """Atomically encrypt and write `vault` to `path`.

    The data is written to a temporary file in the same directory and then
    atomically moved into place with ``os.replace``.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    document = serialize_vault(vault, password)
    payload = json.dumps(document, indent=2).encode("utf-8")

    fd, tmp_name = tempfile.mkstemp(
        prefix=target.name + ".",
        suffix=".tmp",
        dir=str(target.parent),
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target)
    except Exception:
        # Clean up the temporary file on any failure.
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_vault(path: str | os.PathLike[str], password: str) -> Vault:
    """Read the file at `path` and decrypt it with `password`."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise StorageError(f"Could not read vault file: {exc}") from exc
    try:
        document = json.loads(raw)
    except ValueError as exc:
        raise StorageError("The vault file is not valid JSON.") from exc
    return deserialize_vault(document, password)


# Re-export for convenience so callers can catch a single module's errors.
__all__ = [
    "DEFAULT_VAULT_PATH",
    "StorageError",
    "CryptoError",
    "vault_exists",
    "serialize_vault",
    "deserialize_vault",
    "save_vault",
    "load_vault",
]
