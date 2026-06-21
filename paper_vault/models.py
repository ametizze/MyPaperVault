"""Plain data models for the vault and its entries.

These models hold *plaintext* secrets in memory only. They are serialised to
JSON, encrypted, and only the ciphertext is ever written to disk.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import FORMAT_VERSION


def _now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Entry:
    """A single password entry."""

    title: str = ""
    username: str = ""
    password: str = ""
    url: str = ""
    notes: str = ""
    tags: list[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)

    def touch(self) -> None:
        """Update the `updated_at` timestamp to now."""
        self.updated_at = _now_iso()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "username": self.username,
            "password": self.password,
            "url": self.url,
            "notes": self.notes,
            "tags": list(self.tags),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Entry:
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            title=data.get("title", ""),
            username=data.get("username", ""),
            password=data.get("password", ""),
            url=data.get("url", ""),
            notes=data.get("notes", ""),
            tags=list(data.get("tags", [])),
            created_at=data.get("created_at", _now_iso()),
            updated_at=data.get("updated_at", _now_iso()),
        )

    @property
    def tags_text(self) -> str:
        """Tags rendered as comma-separated text for display/editing."""
        return ", ".join(self.tags)


def parse_tags(text: str) -> list[str]:
    """Parse a comma-separated tag string into a clean list of tags."""
    return [tag.strip() for tag in text.split(",") if tag.strip()]


@dataclass
class Vault:
    """The in-memory plaintext vault."""

    version: int = FORMAT_VERSION
    entries: list[Entry] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "entries": [entry.to_dict() for entry in self.entries],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Vault:
        return cls(
            version=data.get("version", FORMAT_VERSION),
            entries=[Entry.from_dict(item) for item in data.get("entries", [])],
        )

    def add(self, entry: Entry) -> None:
        self.entries.append(entry)

    def remove(self, entry_id: str) -> bool:
        """Remove the entry with the given id. Returns True if removed."""
        before = len(self.entries)
        self.entries = [e for e in self.entries if e.id != entry_id]
        return len(self.entries) != before

    def get(self, entry_id: str) -> Entry | None:
        for entry in self.entries:
            if entry.id == entry_id:
                return entry
        return None

    def upsert(self, entry: Entry) -> None:
        """Insert a new entry or replace an existing one with the same id."""
        for index, existing in enumerate(self.entries):
            if existing.id == entry.id:
                self.entries[index] = entry
                return
        self.entries.append(entry)

    def search(self, query: str) -> list[Entry]:
        """Return entries matching `query` across common text fields."""
        query = query.strip().lower()
        if not query:
            return list(self.entries)
        results: list[Entry] = []
        for entry in self.entries:
            haystack = " ".join(
                [
                    entry.title,
                    entry.username,
                    entry.url,
                    entry.notes,
                    " ".join(entry.tags),
                ]
            ).lower()
            if query in haystack:
                results.append(entry)
        return results
