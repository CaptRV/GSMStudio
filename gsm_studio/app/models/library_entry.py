"""
library_entry.py
================
Generic reusable-string library used for Commands, Responses, Operations
and Response Checks.

The GSM State Machine Studio spec treats these four libraries identically:
each stores a unique (id, string, description) triple and never allows
duplicate string entries. Whenever the GUI would create a duplicate value,
the existing ID is returned instead ("get_or_create").
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LibraryEntry:
    """A single deduplicated entry: e.g. a Command, Response, Operation or Response Check."""

    id: int
    value: str
    description: str = ""


class EntryLibrary:
    """
    Deduplicating container of LibraryEntry objects.

    IDs are permanent once assigned and are never reused, even after an
    entry is removed, so that state references never silently point at a
    different string after edits elsewhere.
    """

    def __init__(self) -> None:
        self._entries: dict[int, LibraryEntry] = {}
        self._value_to_id: dict[str, int] = {}
        self._next_id: int = 0

    def get_or_create(self, value: str, description: str = "") -> int:
        """Return the ID for `value`, creating a new entry only if it doesn't already exist."""
        if value in self._value_to_id:
            return self._value_to_id[value]
        entry_id = self._next_id
        self._next_id += 1
        self._entries[entry_id] = LibraryEntry(id=entry_id, value=value, description=description)
        self._value_to_id[value] = entry_id
        return entry_id

    def load_entry(self, entry_id: int, value: str, description: str = "") -> None:
        """Insert an entry with a pre-existing ID (used by JSON/binary importers)."""
        self._entries[entry_id] = LibraryEntry(id=entry_id, value=value, description=description)
        self._value_to_id[value] = entry_id
        self._next_id = max(self._next_id, entry_id + 1)

    def update_value(self, entry_id: int, value: str, description: str = "") -> None:
        """Change an existing entry's string/description in place, keeping its ID."""
        entry = self._entries[entry_id]
        if self._value_to_id.get(entry.value) == entry_id:
            del self._value_to_id[entry.value]
        entry.value = value
        entry.description = description
        self._value_to_id[value] = entry_id

    def get(self, entry_id: int) -> LibraryEntry | None:
        return self._entries.get(entry_id)

    def get_id(self, value: str) -> int | None:
        return self._value_to_id.get(value)

    def remove(self, entry_id: int) -> None:
        entry = self._entries.pop(entry_id, None)
        if entry is not None:
            self._value_to_id.pop(entry.value, None)

    def all(self) -> list[LibraryEntry]:
        return sorted(self._entries.values(), key=lambda e: e.id)

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, entry_id: int) -> bool:
        return entry_id in self._entries
