"""Cryptographic primitives for PaperVault.

This module is intentionally small and isolated. It contains *no* UI, storage,
or business logic so that the security-sensitive code is easy to audit.

Design:
    * Argon2id derives a 256-bit key from the master password.
    * AES-256-GCM provides authenticated encryption.
    * A random salt is generated per vault file.
    * A random 96-bit nonce is generated for every encryption operation.
    * Authenticated additional data (AAD) binds ciphertext to the app/version.

We never implement custom cryptography here; we only compose well-reviewed
primitives from `cryptography` and `argon2-cffi`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import AAD

# --- Argon2id defaults -----------------------------------------------------
# These are sensible interactive defaults. They are stored in the vault file
# so that a vault created with different parameters can still be opened.
DEFAULT_TIME_COST = 3
DEFAULT_MEMORY_COST = 65536  # KiB -> 64 MiB
DEFAULT_PARALLELISM = 4

KEY_LENGTH = 32  # 256-bit key for AES-256-GCM
SALT_LENGTH = 16  # 128-bit salt
NONCE_LENGTH = 12  # 96-bit nonce, the standard/recommended size for GCM


class CryptoError(Exception):
    """Raised when decryption fails (wrong password or corrupted data)."""


@dataclass(frozen=True)
class KdfParams:
    """Parameters for the Argon2id key derivation function."""

    time_cost: int = DEFAULT_TIME_COST
    memory_cost: int = DEFAULT_MEMORY_COST
    parallelism: int = DEFAULT_PARALLELISM

    def to_dict(self) -> dict[str, int]:
        return {
            "time_cost": self.time_cost,
            "memory_cost": self.memory_cost,
            "parallelism": self.parallelism,
        }

    @classmethod
    def from_dict(cls, data: dict[str, int]) -> KdfParams:
        return cls(
            time_cost=int(data["time_cost"]),
            memory_cost=int(data["memory_cost"]),
            parallelism=int(data["parallelism"]),
        )


def generate_salt() -> bytes:
    """Return a fresh random salt suitable for key derivation."""
    return os.urandom(SALT_LENGTH)


def generate_nonce() -> bytes:
    """Return a fresh random nonce suitable for AES-GCM."""
    return os.urandom(NONCE_LENGTH)


def derive_key(password: str, salt: bytes, params: KdfParams | None = None) -> bytes:
    """Derive a 256-bit key from `password` and `salt` using Argon2id.

    The password is encoded as UTF-8. The returned key must be kept in memory
    only; it must never be written to disk.
    """
    if params is None:
        params = KdfParams()
    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=params.time_cost,
        memory_cost=params.memory_cost,
        parallelism=params.parallelism,
        hash_len=KEY_LENGTH,
        type=Type.ID,  # Argon2id
    )


def encrypt(key: bytes, plaintext: bytes, aad: bytes = AAD) -> tuple[bytes, bytes]:
    """Encrypt `plaintext` with AES-256-GCM.

    Returns a ``(nonce, ciphertext)`` tuple. The ciphertext includes the GCM
    authentication tag appended by the `cryptography` library.
    """
    if len(key) != KEY_LENGTH:
        raise ValueError("Key must be 32 bytes for AES-256-GCM.")
    nonce = generate_nonce()
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext, aad)
    return nonce, ciphertext


def decrypt(key: bytes, nonce: bytes, ciphertext: bytes, aad: bytes = AAD) -> bytes:
    """Decrypt and authenticate `ciphertext`.

    Raises :class:`CryptoError` if authentication fails, which happens when the
    key (i.e. master password) is wrong or the data/nonce has been tampered
    with or corrupted.
    """
    if len(key) != KEY_LENGTH:
        raise ValueError("Key must be 32 bytes for AES-256-GCM.")
    aesgcm = AESGCM(key)
    try:
        return aesgcm.decrypt(nonce, ciphertext, aad)
    except InvalidTag as exc:
        raise CryptoError(
            "Unable to unlock vault. The master password may be incorrect "
            "or the file may be corrupted."
        ) from exc


def encrypt_with_password(
    password: str, plaintext: bytes, aad: bytes = AAD
) -> tuple[bytes, bytes, bytes, KdfParams]:
    """Convenience helper: derive a key from `password` and encrypt.

    Returns ``(salt, nonce, ciphertext, params)``.
    """
    params = KdfParams()
    salt = generate_salt()
    key = derive_key(password, salt, params)
    nonce, ciphertext = encrypt(key, plaintext, aad)
    return salt, nonce, ciphertext, params


def decrypt_with_password(
    password: str,
    salt: bytes,
    nonce: bytes,
    ciphertext: bytes,
    params: KdfParams,
    aad: bytes = AAD,
) -> bytes:
    """Convenience helper: derive a key from `password` and decrypt."""
    key = derive_key(password, salt, params)
    return decrypt(key, nonce, ciphertext, aad)
