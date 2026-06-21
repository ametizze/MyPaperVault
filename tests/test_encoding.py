"""Tests for Crockford Base32 encoding/decoding."""

from __future__ import annotations

import os

import pytest

from paper_vault.encoding import decode, encode, format_groups, normalize


def test_roundtrip_random_bytes():
    for length in (0, 1, 2, 3, 5, 8, 16, 33, 100):
        data = os.urandom(length)
        assert decode(encode(data)) == data


def test_known_value():
    # "Hello" -> Crockford Base32. Verify it decodes back exactly.
    code = encode(b"Hello")
    assert decode(code) == b"Hello"


def test_hyphens_spaces_newlines_ignored():
    data = os.urandom(20)
    code = encode(data)
    formatted = format_groups(code)
    assert "-" in formatted or "\n" in formatted or len(code) <= 5
    # Decoding the human-formatted version yields the same bytes.
    assert decode(formatted) == data
    # Explicit messy input with mixed separators.
    messy = "  " + formatted.replace("\n", " \n ") + "  "
    assert decode(messy) == data


def test_lowercase_input():
    data = os.urandom(12)
    code = encode(data)
    assert decode(code.lower()) == data


def test_oil_transcription_normalization():
    # O -> 0, I -> 1, L -> 1
    assert normalize("O") == "0"
    assert normalize("I") == "1"
    assert normalize("L") == "1"
    assert normalize("o") == "0"
    assert normalize("i") == "1"
    assert normalize("l") == "1"
    # A code typed with O/I/L instead of 0/1 still decodes to the same bytes.
    data = os.urandom(10)
    code = encode(data)
    swapped = code.replace("0", "O").replace("1", "I")
    assert decode(swapped) == data


def test_invalid_character_raises():
    with pytest.raises(ValueError):
        decode("!!!")


def test_empty():
    assert encode(b"") == ""
    assert decode("") == b""
