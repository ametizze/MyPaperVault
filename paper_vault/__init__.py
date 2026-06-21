"""PaperVault — a local-first, encrypted terminal password manager.

PaperVault stores passwords in an authenticated-encrypted local file and can
export individual entries as paper-friendly Crockford Base32 backup codes.

No network, no cloud sync, no telemetry. Everything stays on your machine.
"""

__version__ = "1.0.0"
FORMAT_NAME = "PaperVault"
FORMAT_VERSION = 1

# Authenticated additional data used to bind ciphertext to this application
# and format version. Changing this string breaks compatibility on purpose.
AAD = b"PaperVault:v1"

__all__ = ["__version__", "FORMAT_NAME", "FORMAT_VERSION", "AAD"]
