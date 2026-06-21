#!/usr/bin/env bash
# Build a native PaperVault binary on Linux or macOS.
#
# Usage (from the project root):
#     python -m venv .venv
#     source .venv/bin/activate
#     pip install -r requirements.txt
#     ./scripts/build_unix.sh
#
# The resulting binary is dist/PaperVault (a native ELF/Mach-O executable).
# NOTE: PyInstaller does not cross-compile. This does NOT produce a Windows .exe.

set -euo pipefail

cd "$(dirname "$0")/.."

echo "Cleaning previous build artifacts..."
rm -rf build dist

echo "Building PaperVault with PyInstaller..."
pyinstaller --clean --noconfirm PaperVault.spec

echo ""
echo "Done. Binary: dist/PaperVault"
echo "Run it from a real terminal: ./dist/PaperVault"
