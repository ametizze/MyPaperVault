# Build PaperVault.exe on Windows.
#
# Usage (PowerShell, from the project root):
#     python -m venv .venv
#     .venv\Scripts\activate
#     pip install -r requirements.txt
#     .\scripts\build_windows.ps1
#
# The resulting executable is dist\PaperVault.exe

$ErrorActionPreference = "Stop"

Write-Host "Cleaning previous build artifacts..."
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

Write-Host "Building PaperVault.exe with PyInstaller..."
pyinstaller --clean --noconfirm PaperVault.spec

Write-Host ""
Write-Host "Done. Executable: dist\PaperVault.exe"
Write-Host "Run it from a real terminal (Windows Terminal or PowerShell)."
