"""Paper backup codes: export/import a single entry as Crockford Base32.

A paper code is a fully self-contained, encrypted representation of one vault
entry. It embeds everything needed to decrypt it later (KDF parameters, salt,
nonce and ciphertext) so it can be restored even if the original vault file is
lost — as long as the master password is known.

Binary payload layout (before Base32 encoding)::

    offset  size  field
    0       3     magic b"PX1"
    3       1     version (1)
    4       1     argon2 time_cost
    5       4     argon2 memory_cost (big-endian uint32)
    9       1     argon2 parallelism
    10      16    salt
    26      12    nonce
    38      ...   AES-256-GCM ciphertext (includes 16-byte tag)

The whole payload is then encoded with Crockford Base32 and formatted into
human-readable groups. The plaintext that gets encrypted is the JSON of the
single entry, so importing fully reconstructs the entry (title, username,
password, url, notes, tags and timestamps).
"""

from __future__ import annotations

import json
import struct

from . import AAD
from .crypto import (
    KdfParams,
    decrypt,
    derive_key,
    encrypt,
    generate_salt,
)
from .encoding import decode, encode, format_groups
from .models import Entry

MAGIC = b"PX1"
PAPER_VERSION = 1
# Dedicated AAD so a paper code can never be confused with a vault ciphertext.
PAPER_AAD = AAD + b":paper"

# magic(3s) version(B) time_cost(B) memory_cost(I) parallelism(B) salt(16s) nonce(12s)
_HEADER = struct.Struct(">3sBBIB16s12s")


class PaperError(Exception):
    """Raised when a paper code cannot be parsed or decrypted."""


def _safe_label(title: str) -> str:
    """Turn an entry title into an uppercase, hyphenated header label."""
    cleaned = "".join(ch if ch.isalnum() else " " for ch in title.upper())
    parts = cleaned.split()
    label = "-".join(parts)
    return label or "ENTRY"


def export_entry(entry: Entry, password: str) -> str:
    """Encrypt `entry` with `password` and return a formatted paper code.

    The returned string includes a human-readable header line followed by the
    Base32 code grouped for easy transcription.
    """
    plaintext = json.dumps(entry.to_dict(), separators=(",", ":")).encode("utf-8")

    params = KdfParams()
    salt = generate_salt()
    key = derive_key(password, salt, params)
    nonce, ciphertext = encrypt(key, plaintext, PAPER_AAD)

    header = _HEADER.pack(
        MAGIC,
        PAPER_VERSION,
        params.time_cost,
        params.memory_cost,
        params.parallelism,
        salt,
        nonce,
    )
    payload = header + ciphertext
    code = encode(payload)
    body = format_groups(code)

    title_line = f"PX1 {_safe_label(entry.title)}"
    return f"{title_line}\n{body}"


def import_entry(code: str, password: str) -> Entry:
    """Decode and decrypt a paper `code` back into an :class:`Entry`.

    The header line (anything before the Base32 body) is ignored if present;
    only Base32 symbols are decoded. Raises :class:`PaperError` on any failure.
    """
    # Drop a leading human header line such as "PX1 GMAIL-PERSONAL" if present.
    body = _strip_header_line(code)

    try:
        payload = decode(body)
    except ValueError as exc:
        raise PaperError(
            "The paper code contains invalid characters and could not be read."
        ) from exc

    if len(payload) < _HEADER.size:
        raise PaperError("The paper code is incomplete or corrupted.")

    try:
        (
            magic,
            version,
            time_cost,
            memory_cost,
            parallelism,
            salt,
            nonce,
        ) = _HEADER.unpack(payload[: _HEADER.size])
    except struct.error as exc:  # pragma: no cover - defensive
        raise PaperError("The paper code header is corrupted.") from exc

    if magic != MAGIC:
        raise PaperError("This does not look like a PaperVault paper code.")
    if version != PAPER_VERSION:
        raise PaperError(f"Unsupported paper code version: {version}.")

    ciphertext = payload[_HEADER.size :]
    params = KdfParams(
        time_cost=time_cost,
        memory_cost=memory_cost,
        parallelism=parallelism,
    )
    key = derive_key(password, salt, params)

    from .crypto import CryptoError

    try:
        plaintext = decrypt(key, nonce, ciphertext, PAPER_AAD)
    except CryptoError as exc:
        raise PaperError(
            "Unable to decode the paper code. The master password may be "
            "incorrect or the code may be corrupted."
        ) from exc

    try:
        data = json.loads(plaintext.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:  # pragma: no cover - defensive
        raise PaperError("The decoded paper content is not valid.") from exc

    return Entry.from_dict(data)


def _strip_header_line(code: str) -> str:
    """Remove a leading non-Base32 header line (e.g. ``PX1 GMAIL-PERSONAL``).

    The Base32 body uses only hyphens between groups, never spaces, so a first
    line that both starts with the ``PX`` marker *and* contains a space is the
    human header and is dropped. Everything else is treated as body. This is
    safe because :func:`encoding.decode` already ignores hyphens and newlines.
    """
    stripped = code.strip()
    lines = stripped.splitlines()
    if lines:
        first = lines[0].strip()
        if first.upper().startswith("PX") and " " in first:
            return "\n".join(lines[1:])
    return stripped
