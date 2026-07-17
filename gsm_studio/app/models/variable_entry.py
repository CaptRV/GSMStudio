"""
variable_entry.py
=================
Variables are placeholders (e.g. {SERVER_IP}) substitutable inside AT
commands. Unlike Commands/Responses/Operations, variables are addressed
by name rather than by a numeric ID, since command templates reference
them as literal {NAME} tokens.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class VariableEntry:
    name: str
    value: str = ""
    description: str = ""


class VariableLibrary:
    """Name-keyed, deduplicating container of VariableEntry objects."""

    def __init__(self) -> None:
        self._entries: dict[str, VariableEntry] = {}

    def get_or_create(self, name: str, value: str = "", description: str = "") -> str:
        """Return `name`, creating a new entry only if it doesn't already exist."""
        if name not in self._entries:
            self._entries[name] = VariableEntry(name=name, value=value, description=description)
        return name

    def load_entry(self, name: str, value: str = "", description: str = "") -> None:
        """Insert/overwrite an entry (used by JSON/binary importers)."""
        self._entries[name] = VariableEntry(name=name, value=value, description=description)

    def get(self, name: str) -> VariableEntry | None:
        return self._entries.get(name)

    def set_value(self, name: str, value: str) -> None:
        entry = self._entries.setdefault(name, VariableEntry(name=name))
        entry.value = value

    def remove(self, name: str) -> None:
        self._entries.pop(name, None)

    def all(self) -> list[VariableEntry]:
        return sorted(self._entries.values(), key=lambda e: e.name)

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, name: str) -> bool:
        return name in self._entries
