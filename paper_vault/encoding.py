"""Crockford Base32 encoding/decoding for paper backup codes.

Crockford Base32 is designed to be human-friendly:
    * It uses an alphabet that excludes the ambiguous letters I, L, O, U.
    * Decoding is case-insensitive.
    * It tolerates common transcription mistakes.

Reference: https://www.crockford.com/base32.html

For PaperVault we additionally tolerate hyphens, spaces and newlines in the
input (they are formatting only) and we normalise the classic confusable
characters so that a human re-typing a code is forgiven small mistakes:

    O -> 0
    I -> 1
    L -> 1

This module operates on raw ``bytes`` <-> ``str`` and does not know anything
about cryptography or the vault format.
"""

from __future__ import annotations

# Standard Crockford Base32 alphabet (no I, L, O, U).
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"

# Map from symbol -> 5-bit value, including Crockford's tolerated aliases.
_DECODE_MAP: dict[str, int] = {char: value for value, char in enumerate(_ALPHABET)}
# Crockford treats these as their numeric look-alikes on decode.
_DECODE_MAP.update({"O": 0, "o": 0, "I": 1, "i": 1, "L": 1, "l": 1})
# Lowercase forms of the regular alphabet.
_DECODE_MAP.update({char.lower(): value for value, char in enumerate(_ALPHABET)})

# Characters that are formatting only and stripped before decoding.
_IGNORED = {"-", " ", "\t", "\n", "\r"}


def encode(data: bytes) -> str:
    """Encode raw bytes as an (unformatted) Crockford Base32 string.

    The output is padded to a 5-bit boundary by zero-filling the final group,
    which is how :func:`decode` expects to read it back. No padding characters
    are emitted.
    """
    if not data:
        return ""

    # Accumulate bits into an integer and peel off 5 bits at a time.
    bit_buffer = 0
    bit_count = 0
    output: list[str] = []
    for byte in data:
        bit_buffer = (bit_buffer << 8) | byte
        bit_count += 8
        while bit_count >= 5:
            bit_count -= 5
            index = (bit_buffer >> bit_count) & 0b11111
            output.append(_ALPHABET[index])
    if bit_count > 0:
        # Left-align the remaining bits in a final 5-bit group.
        index = (bit_buffer << (5 - bit_count)) & 0b11111
        output.append(_ALPHABET[index])
    return "".join(output)


def normalize(text: str) -> str:
    """Strip formatting characters and normalise to canonical symbols.

    Hyphens, spaces, tabs and newlines are removed. Confusable characters are
    mapped to their Crockford equivalents. The result contains only characters
    from the canonical uppercase alphabet.
    """
    result: list[str] = []
    for char in text:
        if char in _IGNORED:
            continue
        if char not in _DECODE_MAP:
            raise ValueError(f"Invalid Base32 character: {char!r}")
        value = _DECODE_MAP[char]
        result.append(_ALPHABET[value])
    return "".join(result)


def decode(text: str) -> bytes:
    """Decode a Crockford Base32 string back into raw bytes.

    Tolerates lowercase input, hyphens, spaces, newlines and the common
    O/I/L transcription mistakes. Raises :class:`ValueError` on invalid input.
    """
    cleaned = normalize(text)
    if not cleaned:
        return b""

    bit_buffer = 0
    bit_count = 0
    output = bytearray()
    for char in cleaned:
        bit_buffer = (bit_buffer << 5) | _DECODE_MAP[char]
        bit_count += 5
        if bit_count >= 8:
            bit_count -= 8
            output.append((bit_buffer >> bit_count) & 0xFF)
    # Any leftover bits (< 8) are zero-padding introduced by encode().
    return bytes(output)


def format_groups(code: str, group_size: int = 5, groups_per_line: int = 4) -> str:
    """Format a Base32 string into readable hyphen-separated groups.

    Example: ``"8FJ3K92MZQ7TVA2"`` -> ``"8FJ3K-92MZQ-7TVA2"`` with line breaks
    every ``groups_per_line`` groups.
    """
    groups = [code[i : i + group_size] for i in range(0, len(code), group_size)]
    lines: list[str] = []
    for i in range(0, len(groups), groups_per_line):
        lines.append("-".join(groups[i : i + groups_per_line]))
    return "\n".join(lines)
