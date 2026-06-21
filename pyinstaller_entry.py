"""Frozen-build entry point for PaperVault (PyInstaller).

PyInstaller runs the target script as ``__main__`` with no package context, so
pointing it directly at ``paper_vault/main.py`` would break that module's
relative imports (``from . import ...``). This thin launcher imports the package
normally, which keeps every relative import inside ``paper_vault`` working.
"""

from __future__ import annotations

import sys

from paper_vault.main import main

if __name__ == "__main__":
    sys.exit(main())
