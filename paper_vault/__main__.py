"""Allow ``python -m paper_vault`` to launch the application."""

from __future__ import annotations

import sys

from .main import main

if __name__ == "__main__":
    sys.exit(main())
