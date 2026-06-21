# PaperVault `PX1`

**Local encrypted terminal password manager.**

```
PaperVault PX1
Local encrypted terminal password manager
```

PaperVault is a local-first, terminal (TUI) password manager. It stores your
passwords in a single authenticated-encrypted file on your own machine, and it
can export any entry as a **paper-friendly backup code** you can write down in a
physical notebook. Anyone who sees the notebook page or the vault file cannot
read your real passwords without the master password.

There is **no** network code, no cloud sync, no telemetry, and no analytics.
Everything happens locally.

---

## Features

- Old-school terminal interface built with [Textual](https://textual.textualize.io/).
- Strong, standard cryptography — no home-grown crypto:
  - **Argon2id** to derive a 256-bit key from your master password.
  - **AES-256-GCM** authenticated encryption.
  - Random salt per vault, random nonce per encryption.
- Searchable entry table with keyboard navigation.
- Add / edit / delete entries, reveal/copy passwords.
- **Paper backup codes** in Crockford Base32 — readable, hyphen-grouped, and
  tolerant of transcription mistakes (`O→0`, `I→1`, `L→1`, case, spaces, dashes).
- Atomic saves (write-to-temp-then-replace) so a crash mid-write won't corrupt
  your vault.
- Optional clipboard support that fails gracefully and auto-clears.

---

## Security model

| Layer | Choice |
|-------|--------|
| Key derivation | Argon2id (`time_cost=3`, `memory_cost=64 MiB`, `parallelism=4`) |
| Encryption | AES-256-GCM (authenticated) |
| Salt | 16 random bytes per vault file |
| Nonce | 12 random bytes per encryption operation |
| AAD | `b"PaperVault:v1"` (paper codes use `b"PaperVault:v1:paper"`) |
| Randomness | `os.urandom` |

- The **master password is never written to disk.** It exists only in memory
  while the app is running.
- The **plaintext vault is never written to disk.** Only the encrypted
  ciphertext (inside the `data` field) is stored.
- If decryption fails, you get a friendly message rather than a stack trace:

  ```text
  Unable to unlock vault. The master password may be incorrect or the file may be corrupted.
  ```

### Encrypted vault file format

The vault file is JSON, but all secrets live inside the encrypted `data` field:

```json
{
  "format": "PaperVault",
  "version": 1,
  "kdf": {
    "name": "argon2id",
    "time_cost": 3,
    "memory_cost": 65536,
    "parallelism": 4,
    "salt": "base64url-value"
  },
  "cipher": {
    "name": "aes-256-gcm",
    "nonce": "base64url-value"
  },
  "data": "base64url-ciphertext"
}
```

---

## Threat model

### What PaperVault protects against

- **A stolen or copied vault file.** Without the master password, the encrypted
  `data` cannot be decrypted, and Argon2id makes brute-forcing expensive.
- **A stolen or photographed paper backup code.** The code is fully encrypted;
  it is useless without the master password.
- **Silent tampering / corruption.** AES-GCM is authenticated, so any change to
  the ciphertext, nonce, or AAD is detected and decryption fails safely.

### What PaperVault does **not** protect against

- **A compromised machine.** If your computer has malware, a keylogger, or a
  memory scraper while the vault is unlocked, your secrets can be captured. The
  decrypted vault and master password necessarily live in RAM while in use.
- **A weak master password.** Argon2id raises the cost of guessing, but a short
  or common password can still be brute-forced.
- **Shoulder-surfing / screen capture** while a password is revealed.
- **Clipboard snooping.** Other applications may read the system clipboard.
  PaperVault warns you and tries to clear it after ~20 seconds, but this is
  best-effort.
- **Losing your master password.** There is **no recovery and no backdoor.**
  See the warning below.

---

## Installation

Requires **Python 3.11+**.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m paper_vault
```

On Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m paper_vault
```

> `pyperclip` is optional. If it (or a clipboard backend) is unavailable,
> clipboard actions show a clear message and the rest of the app works normally.

---

## Running from source

```bash
# Default vault at ./vault.pvault
python -m paper_vault

# Custom vault path
python -m paper_vault --vault ~/Documents/personal.pvault
```

If you installed the package (`pip install -e .`), a console script is also
available:

```bash
paper-vault --vault ~/Documents/personal.pvault
```

---

## Using PaperVault

### Creating a vault

1. Run `python -m paper_vault`.
2. On the **Welcome / Unlock** screen, confirm the vault path (default
   `./vault.pvault`).
3. Type a strong master password.
4. Choose **Create new** if the file doesn't exist yet, or **Unlock** to open an
   existing vault.

### Adding entries

On the **Dashboard**, the keyboard shortcuts are:

```text
↑ / ↓       Move selection
Enter       Open selected entry
a           Add new entry
e           Edit selected entry
d           Delete selected entry
/           Search
c           Copy selected password
p           Export selected entry as paper code
i           Import paper code
s           Save vault to disk
q           Quit
```

Changes are kept in memory until you press **`s`** to write them to disk.

### Entry detail screen

```text
s       Show/hide password
c       Copy password (clipboard auto-clears after ~20s)
e       Edit entry
p       Export paper code
Esc     Back
```

### Exporting paper backup codes

1. Select an entry and press **`p`** (on the dashboard or detail screen).
2. The **Paper Export** screen shows a code like:

   ```text
   PX1 GMAIL-PERSONAL
   8FJ3K-92MZQ-7TVA2-Q4KXD
   N0V8P-3JW1C-X9A7M-M4Q2B
   A7MZ2-Q9LWP-C8Q1V-K22DM
   ```

3. Press **`c`** to copy it, or **`w`** to save it to a `.txt` file, then write
   it into your notebook.

The code is encrypted with the **same master password** and contains everything
needed to decrypt it later (KDF parameters, salt, nonce, and ciphertext).

### Importing paper backup codes

1. Press **`i`** on the dashboard.
2. Paste or type the code (the leading `PX1 …` header line is optional, and
   hyphens, spaces, newlines and lowercase are all fine).
3. Press **Decrypt** to preview the entry, then **Add to vault**.
4. Press **`s`** on the dashboard to save.

If the code is corrupted or the master password is wrong, you get a friendly
error instead of a crash.

---

## Storage behavior

- Default vault file: `./vault.pvault`
- Saves are **atomic**: data is written to a temporary file in the same
  directory and then `os.replace`d over the target. A crash mid-write cannot
  corrupt an existing vault.

---

## Building a standalone executable

PyInstaller is included in `requirements.txt`. The build is driven by the
checked-in [`PaperVault.spec`](PaperVault.spec), which already bundles the
Textual `.tcss` stylesheet and the dynamic submodules/data files that Textual,
argon2 and cryptography need. It uses [`pyinstaller_entry.py`](pyinstaller_entry.py)
as the entry point (pointing PyInstaller directly at `paper_vault/main.py` would
break that module's relative imports).

> **PyInstaller does not cross-compile.** You must build on the operating system
> you want to target. Building on Linux/WSL produces a Linux binary, **not** a
> Windows `.exe`. To get a real `PaperVault.exe`, run the build **on Windows**.

### Windows (produces `dist\PaperVault.exe`)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pyinstaller --clean --noconfirm PaperVault.spec
# or simply: .\scripts\build_windows.ps1
```

The executable is `dist\PaperVault.exe`. Run it from a real terminal (Windows
Terminal or PowerShell) so the TUI renders correctly.

### Linux / macOS (produces `dist/PaperVault`)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pyinstaller --clean --noconfirm PaperVault.spec
# or simply: ./scripts/build_unix.sh
```

> If you are on **WSL** and want a Windows `.exe`, build from a native Windows
> Python install (PowerShell), not from inside the WSL Linux environment.

---

## Running the tests

```bash
pip install -r requirements.txt
pytest
```

The suite covers the crypto roundtrip and tamper detection, Crockford Base32
encoding/normalization, vault save/load/atomicity, and paper code
export/import.

---

## ⚠️ Recovery warning

**There is no password recovery and no backdoor.**

If you lose your master password, your vault and your paper backup codes are
permanently unreadable. This is by design — it is what keeps a stolen vault or a
photographed notebook page safe.

- **Do not** store your master password in the same place as your vault file.
- **Do not** write your master password next to the paper backup code in your
  notebook.
- Keep the paper backup code and the master password physically separated.

---

## License

MIT.
