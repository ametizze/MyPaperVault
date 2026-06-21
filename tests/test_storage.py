"""Tests for vault storage (save/load, wrong password, atomic write)."""

from __future__ import annotations

import json

import pytest

from paper_vault.crypto import CryptoError
from paper_vault.models import Entry, Vault
from paper_vault.storage import (
    StorageError,
    load_vault,
    save_vault,
    vault_exists,
)


def _sample_vault() -> Vault:
    vault = Vault()
    vault.add(
        Entry(
            title="Gmail Personal",
            username="julio@example.com",
            password="real-password-here",
            url="https://gmail.com",
            notes="2FA enabled",
            tags=["personal", "email"],
        )
    )
    return vault


def test_new_vault_save_and_load(tmp_path):
    path = tmp_path / "vault.pvault"
    save_vault(path, _sample_vault(), "master-pass")
    assert vault_exists(path)

    loaded = load_vault(path, "master-pass")
    assert len(loaded.entries) == 1
    entry = loaded.entries[0]
    assert entry.title == "Gmail Personal"
    assert entry.password == "real-password-here"
    assert entry.tags == ["personal", "email"]


def test_wrong_password_cannot_load(tmp_path):
    path = tmp_path / "vault.pvault"
    save_vault(path, _sample_vault(), "correct-pass")
    with pytest.raises(CryptoError):
        load_vault(path, "incorrect-pass")


def test_atomic_save_creates_valid_json_file(tmp_path):
    path = tmp_path / "vault.pvault"
    save_vault(path, _sample_vault(), "pw")

    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["format"] == "PaperVault"
    assert document["kdf"]["name"] == "argon2id"
    assert document["cipher"]["name"] == "aes-256-gcm"
    # The plaintext password must NOT appear anywhere in the file.
    assert "real-password-here" not in path.read_text(encoding="utf-8")
    assert "data" in document and document["data"]


def test_no_temp_files_left_behind(tmp_path):
    path = tmp_path / "vault.pvault"
    save_vault(path, _sample_vault(), "pw")
    leftovers = [p for p in tmp_path.iterdir() if p.suffix == ".tmp"]
    assert leftovers == []


def test_overwrite_existing_vault(tmp_path):
    path = tmp_path / "vault.pvault"
    save_vault(path, _sample_vault(), "pw")
    updated = _sample_vault()
    updated.add(Entry(title="Second", password="x"))
    save_vault(path, updated, "pw")
    loaded = load_vault(path, "pw")
    assert len(loaded.entries) == 2


def test_corrupted_file_fails_gracefully(tmp_path):
    path = tmp_path / "vault.pvault"
    save_vault(path, _sample_vault(), "pw")
    document = json.loads(path.read_text(encoding="utf-8"))
    # Corrupt the ciphertext.
    document["data"] = document["data"][:-4] + "AAAA"
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(CryptoError):
        load_vault(path, "pw")


def test_malformed_json_raises_storage_error(tmp_path):
    path = tmp_path / "vault.pvault"
    path.write_text("not json at all", encoding="utf-8")
    with pytest.raises(StorageError):
        load_vault(path, "pw")
