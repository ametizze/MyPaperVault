"""Tests for paper backup code export/import."""

from __future__ import annotations

import pytest

from paper_vault.models import Entry
from paper_vault.paper import PaperError, export_entry, import_entry


def _entry() -> Entry:
    return Entry(
        title="Gmail Personal",
        username="julio@example.com",
        password="real-password-here",
        url="https://gmail.com",
        notes="2FA enabled",
        tags=["personal", "email"],
    )


def test_export_then_import_roundtrip():
    original = _entry()
    code = export_entry(original, "master-pass")
    restored = import_entry(code, "master-pass")
    assert restored.title == original.title
    assert restored.username == original.username
    assert restored.password == original.password
    assert restored.url == original.url
    assert restored.notes == original.notes
    assert restored.tags == original.tags
    assert restored.id == original.id


def test_export_has_header_and_groups():
    code = export_entry(_entry(), "pw")
    lines = code.splitlines()
    assert lines[0].startswith("PX1 ")
    assert "GMAIL-PERSONAL" in lines[0]
    # Body is grouped with hyphens.
    assert "-" in lines[1]


def test_import_tolerates_messy_formatting():
    code = export_entry(_entry(), "pw")
    messy = code.lower().replace("-", " ").replace("\n", "\n  ")
    restored = import_entry(messy, "pw")
    assert restored.password == "real-password-here"


def test_import_without_header_line():
    code = export_entry(_entry(), "pw")
    body_only = "\n".join(code.splitlines()[1:])
    restored = import_entry(body_only, "pw")
    assert restored.title == "Gmail Personal"


def test_wrong_master_password_fails():
    code = export_entry(_entry(), "right-pass")
    with pytest.raises(PaperError):
        import_entry(code, "wrong-pass")


def test_corrupted_paper_code_fails():
    code = export_entry(_entry(), "pw")
    lines = code.splitlines()
    body = lines[1]
    # Flip several characters in the body to corrupt the ciphertext.
    corrupted_body = ("0000-0000-" + body[10:]) if len(body) > 10 else "00000"
    corrupted = lines[0] + "\n" + corrupted_body + "\n" + "\n".join(lines[2:])
    with pytest.raises(PaperError):
        import_entry(corrupted, "pw")


def test_garbage_input_fails():
    with pytest.raises(PaperError):
        import_entry("totally not a paper code @@@", "pw")


def test_too_short_input_fails():
    with pytest.raises(PaperError):
        import_entry("PX1 X\n8FJ3K", "pw")
