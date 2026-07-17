"""
project.py
==========
GsmProject is the top-level in-memory container for everything the GUI
edits: the five reusable libraries plus the state machine plus project
metadata. This is the "Internal Data Model" the whole pipeline (JSON,
Binary, HTML Tree, Validation) is generated from.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from gsm_studio.app.models.library_entry import EntryLibrary
from gsm_studio.app.models.variable_entry import VariableLibrary
from gsm_studio.app.models.state_machine import StateMachine


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class ProjectMeta:
    """Project-level metadata, stored verbatim in the JSON `meta` block."""

    app_version: str = "1.0.0"
    schema_version: int = 1
    project_name: str = "Untitled Project"
    description: str = ""
    created: str = field(default_factory=_now_iso)
    modified: str = field(default_factory=_now_iso)


class GsmProject:
    """
    Top-level container: libraries + state machine + metadata.

    Everything reusable (Commands, Responses, Operations, Response Checks,
    Variables) lives here exactly once; StateEntry rows reference these
    libraries by ID/name rather than embedding strings.
    """

    def __init__(self, meta: Optional[ProjectMeta] = None) -> None:
        self.meta = meta or ProjectMeta()
        self.commands = EntryLibrary()
        self.responses = EntryLibrary()
        self.operations = EntryLibrary()
        self.response_checks = EntryLibrary()
        self.variables = VariableLibrary()
        self.state_machine = StateMachine()

    def touch(self) -> None:
        """Update the `modified` timestamp — call after any mutation."""
        self.meta.modified = _now_iso()

    def find_state_references(self, field_name: str, entry_id: int) -> list[int]:
        """
        "Find References" — IDs of all states whose `field_name` attribute
        equals `entry_id`. e.g. find_state_references("command_id", 3).
        """
        return [
            s.id for s in self.state_machine.all()
            if getattr(s, field_name, None) == entry_id
        ]
