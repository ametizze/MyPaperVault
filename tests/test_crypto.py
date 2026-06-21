"""Tests for the cryptography layer."""

from __future__ import annotations

import pytest

from paper_vault.crypto import (
    CryptoError,
    KdfParams,
    decrypt,
    decrypt_with_password,
    derive_key,
    encrypt,
    encrypt_with_password,
    generate_salt,
)

# Use cheap KDF parameters in tests to keep them fast.
FAST = KdfParams(time_cost=1, memory_cost=8, parallelism=1)


def test_encrypt_decrypt_roundtrip():
    salt = generate_salt()
    key = derive_key("correct horse battery staple", salt, FAST)
    plaintext = b"super secret vault contents"
    nonce, ciphertext = encrypt(key, plaintext)
    assert ciphertext != plaintext
    assert decrypt(key, nonce, ciphertext) == plaintext


def test_wrong_password_fails():
    salt = generate_salt()
    plaintext = b"hello world"
    nonce, ciphertext = encrypt(derive_key("right", salt, FAST), plaintext)
    wrong_key = derive_key("wrong", salt, FAST)
    with pytest.raises(CryptoError):
        decrypt(wrong_key, nonce, ciphertext)


def test_modified_ciphertext_fails():
    salt = generate_salt()
    key = derive_key("pw", salt, FAST)
    nonce, ciphertext = encrypt(key, b"data to protect")
    tampered = bytearray(ciphertext)
    tampered[0] ^= 0xFF
    with pytest.raises(CryptoError):
        decrypt(key, nonce, bytes(tampered))


def test_modified_nonce_fails():
    salt = generate_salt()
    key = derive_key("pw", salt, FAST)
    nonce, ciphertext = encrypt(key, b"data to protect")
    tampered_nonce = bytearray(nonce)
    tampered_nonce[0] ^= 0xFF
    with pytest.raises(CryptoError):
        decrypt(key, bytes(tampered_nonce), ciphertext)


def test_wrong_aad_fails():
    salt = generate_salt()
    key = derive_key("pw", salt, FAST)
    nonce, ciphertext = encrypt(key, b"data", aad=b"PaperVault:v1")
    with pytest.raises(CryptoError):
        decrypt(key, nonce, ciphertext, aad=b"different")


def test_password_helpers_roundtrip():
    salt, nonce, ciphertext, params = encrypt_with_password("master", b"payload")
    recovered = decrypt_with_password("master", salt, nonce, ciphertext, params)
    assert recovered == b"payload"


def test_derive_key_is_deterministic():
    salt = generate_salt()
    a = derive_key("same", salt, FAST)
    b = derive_key("same", salt, FAST)
    assert a == b
    assert len(a) == 32
