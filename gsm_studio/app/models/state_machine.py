"""
state_machine.py
================
Owns all StateEntry rows and computes Previous-State links on demand —
per the spec, Previous State must never be stored, only derived by
scanning next_success_id / next_failure_id across every state.
"""

from __future__ import annotations

from typing import Optional

from gsm_studio.app.models.state_entry import StateEntry


class StateMachine:
    """Collection of StateEntry rows keyed by permanent state ID."""

    def __init__(self) -> None:
        self._states: dict[int, StateEntry] = {}
        self._next_id: int = 0
        self.entry_state_id: Optional[int] = None

    def add_state(self, name: str = "", **fields) -> int:
        """Create a new state and return its permanent ID."""
        state_id = self._next_id
        self._next_id += 1
        self._states[state_id] = StateEntry(
            id=state_id, name=name or f"STATE_{state_id}", **fields
        )
        if self.entry_state_id is None:
            self.entry_state_id = state_id
        return state_id

    def load_state(self, entry: StateEntry) -> None:
        """Insert a StateEntry with a pre-existing ID (used by JSON/binary importers)."""
        self._states[entry.id] = entry
        self._next_id = max(self._next_id, entry.id + 1)

    def remove_state(self, state_id: int) -> None:
        self._states.pop(state_id, None)
        if self.entry_state_id == state_id:
            self.entry_state_id = None

    def get(self, state_id: int) -> Optional[StateEntry]:
        return self._states.get(state_id)

    def all(self) -> list[StateEntry]:
        """All states sorted by permanent ID ascending (the binary export order)."""
        return sorted(self._states.values(), key=lambda s: s.id)

    def get_previous_states(self, state_id: int) -> list[int]:
        """IDs of every state whose success or failure transition targets `state_id`."""
        return [
            s.id for s in self._states.values()
            if s.next_success_id == state_id or s.next_failure_id == state_id
        ]

    def __len__(self) -> int:
        return len(self._states)

    def __contains__(self, state_id: int) -> bool:
        return state_id in self._states
