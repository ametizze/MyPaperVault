"""Command-line entry point for PaperVault.

Usage::

    python -m paper_vault
    python -m paper_vault --vault ~/Documents/personal.pvault

This module only parses arguments and launches the Textual application. All UI
behaviour lives in :mod:`paper_vault.app` and :mod:`paper_vault.ui`.
"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .storage import DEFAULT_VAULT_PATH


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="paper-vault",
        description="PaperVault — a local encrypted terminal password manager.",
    )
    parser.add_argument(
        "--vault",
        "-f",
        default=DEFAULT_VAULT_PATH,
        help=f"Path to the vault file (default: {DEFAULT_VAULT_PATH}).",
    )
    parser.add_argument(
        "--version",
        "-V",
        action="version",
        version=f"PaperVault {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and run the application. Returns a process exit code."""
    args = build_parser().parse_args(argv)

    # Import lazily so that `--help`/`--version` work without Textual installed.
    from .app import PaperVaultApp

    app = PaperVaultApp(vault_path=args.vault)
    app.run()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
