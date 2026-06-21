# PyInstaller spec for PaperVault.
#
# Build a single-file executable:
#     pyinstaller PaperVault.spec
#
# Run this on the OS you want to target:
#     * On Windows -> produces dist/PaperVault.exe
#     * On Linux/macOS -> produces dist/PaperVault (native binary)
#
# PyInstaller does NOT cross-compile. A Windows .exe must be built on Windows.

from PyInstaller.utils.hooks import collect_all

# Bundle the Textual stylesheet that ships with PaperVault.
datas = [("paper_vault/ui/styles.tcss", "paper_vault/ui")]
binaries = []
hiddenimports = [
    "paper_vault.app",
    "paper_vault.ui.screens",
    "paper_vault.ui.widgets",
]

# Textual, argon2 and cryptography ship data files / dynamic submodules that
# PyInstaller cannot always discover automatically. collect_all grabs them all.
for package in ("textual", "argon2", "cryptography"):
    pkg_datas, pkg_binaries, pkg_hiddenimports = collect_all(package)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hiddenimports

# pyperclip is optional; include it if it is installed.
try:
    import pyperclip  # noqa: F401

    hiddenimports.append("pyperclip")
except Exception:
    pass


a = Analysis(
    ["pyinstaller_entry.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="PaperVault",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # PaperVault is a terminal app; keep the console.
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
