"""All Textual screens for PaperVault.

Screens are intentionally thin: they render widgets and delegate vault logic to
:class:`paper_vault.app.PaperVaultApp`. Errors are caught and shown as friendly
notifications/labels instead of crashing the UI.
"""

from __future__ import annotations

from pathlib import Path

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import (
    Center,
    Container,
    Horizontal,
    Vertical,
    VerticalScroll,
)
from textual.screen import ModalScreen, Screen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    Static,
    TextArea,
)

from .. import __version__
from ..crypto import CryptoError
from ..models import Entry, parse_tags
from ..paper import PaperError, export_entry, import_entry
from ..storage import StorageError
from .widgets import LabeledInput


def _set_read_only(text_area: TextArea, value: bool = True) -> None:
    """Best-effort set read-only on a TextArea across Textual versions."""
    try:
        text_area.read_only = value
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 1. Welcome / Unlock screen
# ---------------------------------------------------------------------------
class UnlockScreen(Screen):
    """Welcome screen to create or unlock a vault."""

    BINDINGS = [
        Binding("escape", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with Center():
            with Vertical(id="unlock-box"):
                yield Static("PaperVault PX1", id="unlock-title", classes="brand")
                yield Static(
                    "Local encrypted terminal password manager",
                    classes="subtle",
                )
                yield Static(f"version {__version__}", classes="subtle")
                yield Static("", id="unlock-spacer")
                self.path_field = LabeledInput(
                    "Vault path",
                    value=self.app.vault_path,
                    placeholder="./vault.pvault",
                    input_id="vault-path",
                )
                yield self.path_field
                self.password_field = LabeledInput(
                    "Master pass",
                    password=True,
                    placeholder="master password",
                    input_id="master-password",
                )
                yield self.password_field
                yield Static("", id="unlock-status", classes="status")
                with Horizontal(id="unlock-buttons"):
                    yield Button("Unlock", variant="primary", id="unlock")
                    yield Button("Create new", variant="success", id="create")
                    yield Button("Quit", variant="error", id="quit")
                yield Static(
                    "Tip: if the file does not exist yet, use 'Create new'.",
                    classes="subtle",
                )
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_hint()
        self.password_field.input.focus()

    def _refresh_hint(self) -> None:
        path = self.path_field.value or self.app.vault_path
        status = self.query_one("#unlock-status", Static)
        if self.app.file_exists(Path(path).expanduser()):
            status.update("A vault exists at this path. Enter password and Unlock.")
        else:
            status.update("No vault at this path yet. Use 'Create new'.")

    @on(Input.Changed, "#vault-path")
    def _on_path_changed(self, event: Input.Changed) -> None:
        self._refresh_hint()

    @on(Input.Submitted)
    def _on_submit(self, event: Input.Submitted) -> None:
        self._unlock()

    @on(Button.Pressed, "#unlock")
    def _on_unlock(self, event: Button.Pressed) -> None:
        self._unlock()

    @on(Button.Pressed, "#create")
    def _on_create(self, event: Button.Pressed) -> None:
        self._create()

    @on(Button.Pressed, "#quit")
    def _on_quit(self, event: Button.Pressed) -> None:
        self.app.exit()

    def action_quit(self) -> None:
        self.app.exit()

    def _resolved_path(self) -> str:
        path = (self.path_field.value or self.app.vault_path).strip()
        return str(Path(path).expanduser())

    def _set_status(self, message: str, error: bool = False) -> None:
        status = self.query_one("#unlock-status", Static)
        status.update(message)
        status.set_class(error, "error")

    def _unlock(self) -> None:
        path = self._resolved_path()
        password = self.password_field.value
        if not self.app.file_exists(path):
            self._set_status("No vault found at that path. Use 'Create new'.", error=True)
            return
        if not password:
            self._set_status("Enter your master password.", error=True)
            return
        try:
            self.app.unlock_vault(path, password)
        except CryptoError:
            self._set_status(
                "Unable to unlock vault. The master password may be "
                "incorrect or the file may be corrupted.",
                error=True,
            )
            return
        except StorageError as exc:
            self._set_status(str(exc), error=True)
            return
        self.app.push_screen(DashboardScreen())

    def _create(self) -> None:
        path = self._resolved_path()
        password = self.password_field.value
        if not password:
            self._set_status(
                "Choose a master password to protect the new vault.", error=True
            )
            return
        if self.app.file_exists(path):
            self._set_status(
                "A file already exists at that path. Use 'Unlock' instead.",
                error=True,
            )
            return
        try:
            self.app.create_vault(path, password)
        except StorageError as exc:
            self._set_status(str(exc), error=True)
            return
        self.notify("New vault created.", title="PaperVault")
        self.app.push_screen(DashboardScreen())


# ---------------------------------------------------------------------------
# 2. Main dashboard
# ---------------------------------------------------------------------------
class DashboardScreen(Screen):
    """Searchable table of entries with keyboard shortcuts."""

    BINDINGS = [
        Binding("a", "add", "Add"),
        Binding("e", "edit", "Edit"),
        Binding("d", "delete", "Delete"),
        Binding("enter", "open", "Open", priority=True),
        Binding("slash", "search", "Search"),
        Binding("c", "copy", "Copy pw"),
        Binding("p", "export", "Paper export"),
        Binding("i", "import", "Paper import"),
        Binding("s", "save", "Save"),
        Binding("q", "quit", "Quit"),
        Binding("escape", "clear_search", "Clear search"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="dashboard"):
            yield Input(placeholder="Search… (press /)", id="search")
            yield DataTable(id="entries", cursor_type="row", zebra_stripes=True)
            yield Static("", id="dash-status", classes="status")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#entries", DataTable)
        table.add_columns("Title", "Username", "URL", "Tags", "Updated At")
        self._reload()
        table.focus()

    # --- helpers -----------------------------------------------------------
    def _query(self) -> str:
        return self.query_one("#search", Input).value

    def _reload(self) -> None:
        assert self.app.vault is not None
        table = self.query_one("#entries", DataTable)
        table.clear()
        entries = self.app.vault.search(self._query())
        for entry in sorted(entries, key=lambda e: e.title.lower()):
            updated = entry.updated_at[:19].replace("T", " ")
            table.add_row(
                entry.title or "(untitled)",
                entry.username,
                entry.url,
                entry.tags_text,
                updated,
                key=entry.id,
            )
        self._update_status()

    def _update_status(self) -> None:
        assert self.app.vault is not None
        count = len(self.app.vault.entries)
        dirty = " • unsaved changes (press s to save)" if self.app.dirty else ""
        path = self.app.vault_display_path
        self.query_one("#dash-status", Static).update(
            f"{count} entr{'y' if count == 1 else 'ies'} • {path}{dirty}"
        )

    def _selected_id(self) -> str | None:
        table = self.query_one("#entries", DataTable)
        if table.row_count == 0:
            return None
        try:
            row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
            return row_key.value
        except Exception:
            return None

    def _selected_entry(self) -> Entry | None:
        entry_id = self._selected_id()
        if entry_id is None or self.app.vault is None:
            return None
        return self.app.vault.get(entry_id)

    # --- search ------------------------------------------------------------
    @on(Input.Changed, "#search")
    def _on_search_changed(self, event: Input.Changed) -> None:
        self._reload()

    @on(Input.Submitted, "#search")
    def _on_search_submitted(self, event: Input.Submitted) -> None:
        self.query_one("#entries", DataTable).focus()

    def action_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_clear_search(self) -> None:
        search = self.query_one("#search", Input)
        if search.value:
            search.value = ""
            self._reload()
        self.query_one("#entries", DataTable).focus()

    # --- row open ----------------------------------------------------------
    @on(DataTable.RowSelected)
    def _on_row_selected(self, event: DataTable.RowSelected) -> None:
        self.action_open()

    def action_open(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self.notify("No entry selected.", severity="warning")
            return
        self.app.push_screen(EntryDetailScreen(entry.id))

    # --- CRUD --------------------------------------------------------------
    def action_add(self) -> None:
        self.app.push_screen(EntryFormScreen(None), self._on_form_result)

    def action_edit(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self.notify("No entry selected.", severity="warning")
            return
        self.app.push_screen(EntryFormScreen(entry.id), self._on_form_result)

    def _on_form_result(self, entry: Entry | None) -> None:
        if entry is None or self.app.vault is None:
            return
        self.app.vault.upsert(entry)
        self.app.mark_dirty()
        self._reload()
        self.notify("Entry saved in memory. Press 's' to write to disk.")

    def action_delete(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self.notify("No entry selected.", severity="warning")
            return
        self.app.push_screen(
            ConfirmDeleteScreen(entry.title or "(untitled)"),
            lambda confirmed: self._do_delete(entry.id, confirmed),
        )

    def _do_delete(self, entry_id: str, confirmed: bool | None) -> None:
        if not confirmed or self.app.vault is None:
            return
        if self.app.vault.remove(entry_id):
            self.app.mark_dirty()
            self._reload()
            self.notify("Entry deleted (in memory). Press 's' to save.")

    # --- clipboard ---------------------------------------------------------
    def action_copy(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self.notify("No entry selected.", severity="warning")
            return
        from .. import clipboard

        result = clipboard.copy(entry.password)
        self.notify(
            result.message,
            severity="information" if result.ok else "warning",
            title="Clipboard",
        )

    # --- paper -------------------------------------------------------------
    def action_export(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self.notify("No entry selected.", severity="warning")
            return
        try:
            code = export_entry(entry, self.app.master_password)
        except Exception:
            self.notify("Could not generate paper code.", severity="error")
            return
        self.app.push_screen(PaperExportScreen(entry.title, code))

    def action_import(self) -> None:
        self.app.push_screen(PaperImportScreen(), self._on_import_result)

    def _on_import_result(self, entry: Entry | None) -> None:
        if entry is None or self.app.vault is None:
            return
        self.app.vault.upsert(entry)
        self.app.mark_dirty()
        self._reload()
        self.notify(f"Imported '{entry.title}'. Press 's' to save.")

    # --- save / quit -------------------------------------------------------
    def action_save(self) -> None:
        try:
            self.app.save()
        except (StorageError, OSError) as exc:
            self.notify(f"Save failed: {exc}", severity="error")
            return
        self._update_status()
        self.notify("Vault saved.", title="PaperVault")

    def action_quit(self) -> None:
        if self.app.dirty:
            self.app.push_screen(ConfirmQuitScreen(), self._on_quit_confirm)
        else:
            self.app.exit()

    def _on_quit_confirm(self, choice: str | None) -> None:
        if choice == "save":
            try:
                self.app.save()
            except (StorageError, OSError) as exc:
                self.notify(f"Save failed: {exc}", severity="error")
                return
            self.app.exit()
        elif choice == "discard":
            self.app.exit()
        # "cancel" or None -> stay


# ---------------------------------------------------------------------------
# 3. Entry detail screen
# ---------------------------------------------------------------------------
class EntryDetailScreen(Screen):
    """Read-only view of a single entry with reveal/copy/edit actions."""

    BINDINGS = [
        Binding("s", "toggle_password", "Show/Hide pw"),
        Binding("c", "copy", "Copy pw"),
        Binding("e", "edit", "Edit"),
        Binding("p", "export", "Paper export"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, entry_id: str) -> None:
        super().__init__()
        self.entry_id = entry_id
        self._revealed = False

    def compose(self) -> ComposeResult:
        yield Header()
        with Center():
            with VerticalScroll(id="detail-box"):
                yield Static("", id="detail-title", classes="brand")
                yield Static("", id="detail-username")
                yield Static("", id="detail-password")
                yield Static("", id="detail-url")
                yield Static("", id="detail-tags")
                yield Static("Notes:", classes="subtle")
                yield Static("", id="detail-notes")
                yield Static("", id="detail-meta", classes="subtle")
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_view()

    def _entry(self) -> Entry | None:
        if self.app.vault is None:
            return None
        return self.app.vault.get(self.entry_id)

    def _refresh_view(self) -> None:
        entry = self._entry()
        if entry is None:
            self.notify("Entry no longer exists.", severity="warning")
            self.app.pop_screen()
            return
        self.query_one("#detail-title", Static).update(entry.title or "(untitled)")
        self.query_one("#detail-username", Static).update(
            f"Username: {entry.username or '-'}"
        )
        pw = entry.password if self._revealed else "•" * max(len(entry.password), 8)
        hint = "  (s to hide)" if self._revealed else "  (s to reveal)"
        self.query_one("#detail-password", Static).update(f"Password: {pw}{hint}")
        self.query_one("#detail-url", Static).update(f"URL: {entry.url or '-'}")
        self.query_one("#detail-tags", Static).update(f"Tags: {entry.tags_text or '-'}")
        self.query_one("#detail-notes", Static).update(entry.notes or "-")
        self.query_one("#detail-meta", Static).update(
            f"Created {entry.created_at[:19].replace('T', ' ')} • "
            f"Updated {entry.updated_at[:19].replace('T', ' ')}"
        )

    def action_toggle_password(self) -> None:
        self._revealed = not self._revealed
        self._refresh_view()

    def action_copy(self) -> None:
        entry = self._entry()
        if entry is None:
            return
        from .. import clipboard

        result = clipboard.copy(entry.password)
        self.notify(
            result.message,
            severity="information" if result.ok else "warning",
            title="Clipboard",
        )

    def action_edit(self) -> None:
        self.app.push_screen(EntryFormScreen(self.entry_id), self._on_edited)

    def _on_edited(self, entry: Entry | None) -> None:
        if entry is None or self.app.vault is None:
            return
        self.app.vault.upsert(entry)
        self.app.mark_dirty()
        self._refresh_view()
        self.notify("Entry updated (in memory). Press 's' on the dashboard to save.")

    def action_export(self) -> None:
        entry = self._entry()
        if entry is None:
            return
        try:
            code = export_entry(entry, self.app.master_password)
        except Exception:
            self.notify("Could not generate paper code.", severity="error")
            return
        self.app.push_screen(PaperExportScreen(entry.title, code))

    def action_back(self) -> None:
        self.app.pop_screen()


# ---------------------------------------------------------------------------
# 4. Add / Edit entry screen
# ---------------------------------------------------------------------------
class EntryFormScreen(Screen):
    """Create a new entry or edit an existing one.

    Dismisses with the resulting :class:`Entry` on save, or ``None`` on cancel.
    """

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("ctrl+s", "save", "Save"),
    ]

    def __init__(self, entry_id: str | None) -> None:
        super().__init__()
        self.entry_id = entry_id

    def compose(self) -> ComposeResult:
        existing = None
        if self.entry_id is not None and self.app.vault is not None:
            existing = self.app.vault.get(self.entry_id)
        heading = "Edit entry" if existing else "Add entry"

        yield Header()
        with Center():
            with VerticalScroll(id="form-box"):
                yield Static(heading, classes="brand")
                self.f_title = LabeledInput(
                    "Title", value=existing.title if existing else "", input_id="f-title"
                )
                self.f_username = LabeledInput(
                    "Username", value=existing.username if existing else ""
                )
                self.f_password = LabeledInput(
                    "Password",
                    value=existing.password if existing else "",
                    password=True,
                )
                self.f_url = LabeledInput("URL", value=existing.url if existing else "")
                self.f_tags = LabeledInput(
                    "Tags",
                    value=existing.tags_text if existing else "",
                    placeholder="comma, separated, tags",
                )
                yield self.f_title
                yield self.f_username
                yield self.f_password
                yield self.f_url
                yield self.f_tags
                yield Label("Notes", classes="subtle")
                self.f_notes = TextArea(existing.notes if existing else "", id="f-notes")
                yield self.f_notes
                yield Static("", id="form-status", classes="status")
                with Horizontal(id="form-buttons"):
                    yield Button("Save", variant="success", id="save")
                    yield Button("Cancel", variant="error", id="cancel")
        yield Footer()

    def on_mount(self) -> None:
        self.f_title.input.focus()

    @on(Button.Pressed, "#save")
    def _on_save(self, event: Button.Pressed) -> None:
        self.action_save()

    @on(Button.Pressed, "#cancel")
    def _on_cancel(self, event: Button.Pressed) -> None:
        self.action_cancel()

    def action_save(self) -> None:
        title = self.f_title.value.strip()
        if not title:
            self.query_one("#form-status", Static).update("[b]Title is required.[/b]")
            self.f_title.input.focus()
            return

        existing = None
        if self.entry_id is not None and self.app.vault is not None:
            existing = self.app.vault.get(self.entry_id)

        if existing is not None:
            entry = existing
            entry.title = title
            entry.username = self.f_username.value
            entry.password = self.f_password.value
            entry.url = self.f_url.value
            entry.tags = parse_tags(self.f_tags.value)
            entry.notes = self.f_notes.text
            entry.touch()
        else:
            entry = Entry(
                title=title,
                username=self.f_username.value,
                password=self.f_password.value,
                url=self.f_url.value,
                tags=parse_tags(self.f_tags.value),
                notes=self.f_notes.text,
            )
        self.dismiss(entry)

    def action_cancel(self) -> None:
        self.dismiss(None)


# ---------------------------------------------------------------------------
# 5. Paper export screen
# ---------------------------------------------------------------------------
class PaperExportScreen(Screen):
    """Display a paper backup code with copy/save actions."""

    BINDINGS = [
        Binding("c", "copy", "Copy code"),
        Binding("w", "save_txt", "Save .txt"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, title: str, code: str) -> None:
        super().__init__()
        self._title = title
        self._code = code

    def compose(self) -> ComposeResult:
        yield Header()
        with Center():
            with Vertical(id="paper-box"):
                yield Static("Paper backup code", classes="brand")
                yield Static(
                    "Write this in your notebook. Keep it away from the master password.",
                    classes="subtle",
                )
                area = TextArea(self._code, id="paper-code")
                _set_read_only(area, True)
                yield area
                yield Static("", id="paper-status", classes="status")
                with Horizontal(id="paper-buttons"):
                    yield Button("Copy", variant="primary", id="copy")
                    yield Button("Save .txt", variant="success", id="save")
                    yield Button("Back", variant="default", id="back")
        yield Footer()

    @on(Button.Pressed, "#copy")
    def _b_copy(self, event: Button.Pressed) -> None:
        self.action_copy()

    @on(Button.Pressed, "#save")
    def _b_save(self, event: Button.Pressed) -> None:
        self.action_save_txt()

    @on(Button.Pressed, "#back")
    def _b_back(self, event: Button.Pressed) -> None:
        self.action_back()

    def action_copy(self) -> None:
        from .. import clipboard

        result = clipboard.copy(self._code, clear_after=None)
        self.notify(
            result.message,
            severity="information" if result.ok else "warning",
            title="Clipboard",
        )

    def action_save_txt(self) -> None:
        safe = "".join(c if c.isalnum() else "_" for c in self._title) or "entry"
        path = Path.cwd() / f"papervault_{safe}.txt"
        try:
            path.write_text(self._code + "\n", encoding="utf-8")
        except OSError as exc:
            self.query_one("#paper-status", Static).update(f"Save failed: {exc}")
            return
        self.query_one("#paper-status", Static).update(f"Saved to {path}")

    def action_back(self) -> None:
        self.app.pop_screen()


# ---------------------------------------------------------------------------
# 6. Paper import screen
# ---------------------------------------------------------------------------
class PaperImportScreen(Screen):
    """Paste/type a paper code, decrypt it and add it to the vault.

    Dismisses with the imported :class:`Entry` on success, or ``None``.
    """

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("ctrl+d", "decrypt", "Decrypt"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._preview: Entry | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Center():
            with Vertical(id="import-box"):
                yield Static("Import paper backup code", classes="brand")
                yield Static(
                    "Paste the code below. Hyphens, spaces and case do not matter.",
                    classes="subtle",
                )
                self.code_area = TextArea("", id="import-code")
                yield self.code_area
                yield Static("", id="import-status", classes="status")
                yield Static("", id="import-preview")
                with Horizontal(id="import-buttons"):
                    yield Button("Decrypt", variant="primary", id="decrypt")
                    yield Button("Add to vault", variant="success", id="add")
                    yield Button("Cancel", variant="error", id="cancel")
        yield Footer()

    def on_mount(self) -> None:
        self.code_area.focus()

    @on(Button.Pressed, "#decrypt")
    def _b_decrypt(self, event: Button.Pressed) -> None:
        self.action_decrypt()

    @on(Button.Pressed, "#add")
    def _b_add(self, event: Button.Pressed) -> None:
        self._add()

    @on(Button.Pressed, "#cancel")
    def _b_cancel(self, event: Button.Pressed) -> None:
        self.action_cancel()

    def action_decrypt(self) -> None:
        code = self.code_area.text.strip()
        status = self.query_one("#import-status", Static)
        if not code:
            status.update("Paste a paper code first.")
            return
        try:
            entry = import_entry(code, self.app.master_password)
        except PaperError as exc:
            self._preview = None
            status.update(str(exc))
            self.query_one("#import-preview", Static).update("")
            return
        self._preview = entry
        status.update("Decrypted successfully. Review and add to vault.")
        self.query_one("#import-preview", Static).update(
            f"Title: {entry.title}\nUsername: {entry.username}\n"
            f"URL: {entry.url}\nTags: {entry.tags_text}"
        )

    def _add(self) -> None:
        if self._preview is None:
            self.query_one("#import-status", Static).update(
                "Decrypt the code before adding it."
            )
            return
        self.dismiss(self._preview)

    def action_cancel(self) -> None:
        self.dismiss(None)


# ---------------------------------------------------------------------------
# 7. Confirm delete modal
# ---------------------------------------------------------------------------
class ConfirmDeleteScreen(ModalScreen):
    """Confirm deletion of an entry. Dismisses with True/False."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, title: str) -> None:
        super().__init__()
        self._title = title

    def compose(self) -> ComposeResult:
        with Container(id="modal"):
            yield Static("Delete entry?", classes="brand")
            yield Static(f"This will remove '{self._title}'.")
            with Horizontal(classes="modal-buttons"):
                yield Button("Delete", variant="error", id="confirm")
                yield Button("Cancel", variant="primary", id="cancel")

    @on(Button.Pressed, "#confirm")
    def _confirm(self, event: Button.Pressed) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#cancel")
    def _cancel(self, event: Button.Pressed) -> None:
        self.dismiss(False)

    def action_cancel(self) -> None:
        self.dismiss(False)


class ConfirmQuitScreen(ModalScreen):
    """Ask whether to save before quitting. Dismisses 'save'/'discard'/'cancel'."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def compose(self) -> ComposeResult:
        with Container(id="modal"):
            yield Static("Unsaved changes", classes="brand")
            yield Static("You have unsaved changes. Save before quitting?")
            with Horizontal(classes="modal-buttons"):
                yield Button("Save & quit", variant="success", id="save")
                yield Button("Discard", variant="error", id="discard")
                yield Button("Cancel", variant="primary", id="cancel")

    @on(Button.Pressed, "#save")
    def _save(self, event: Button.Pressed) -> None:
        self.dismiss("save")

    @on(Button.Pressed, "#discard")
    def _discard(self, event: Button.Pressed) -> None:
        self.dismiss("discard")

    @on(Button.Pressed, "#cancel")
    def _cancel(self, event: Button.Pressed) -> None:
        self.dismiss("cancel")

    def action_cancel(self) -> None:
        self.dismiss("cancel")
