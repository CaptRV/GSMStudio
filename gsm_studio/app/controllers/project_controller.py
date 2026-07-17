"""
project_controller.py
======================
The single mutation surface for a GsmProject. All GUI-driven edits go
through this controller so that deduplication and undo/redo are enforced
uniformly, regardless of which view triggered the change.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Optional

from gsm_studio.app.models.project import GsmProject
from gsm_studio.app.services.undo_manager import UndoManager, Command

_LIBRARY_FIELD_MAP = {
    "commands": "command_id",
    "responses": "response_id",
    "operations": "operation_index",
    "response_checks": "response_check_index",
}


class ProjectController:
    """Owns a GsmProject and the UndoManager that mediates all mutations to it."""

    def __init__(self, project: Optional[GsmProject] = None) -> None:
        self.project = project or GsmProject()
        self.undo_manager = UndoManager()

    # ── Project lifecycle ────────────────────────────────────────────────

    def new_project(self) -> None:
        self.project = GsmProject()
        self.undo_manager.clear()

    def load_project(self, project: GsmProject) -> None:
        self.project = project
        self.undo_manager.clear()

    # ── State mutations ──────────────────────────────────────────────────

    def add_state(self, name: str = "") -> int:
        holder: dict[str, int] = {}

        def _do() -> None:
            holder["id"] = self.project.state_machine.add_state(name)
            self.project.touch()

        def _undo() -> None:
            self.project.state_machine.remove_state(holder["id"])
            self.project.touch()

        self.undo_manager.execute(Command("Add State", _do, _undo))
        return holder["id"]

    def delete_state(self, state_id: int) -> None:
        removed_state = self.project.state_machine.get(state_id)
        if removed_state is None:
            return
        snapshot = replace(removed_state)

        def _do() -> None:
            self.project.state_machine.remove_state(state_id)
            self.project.touch()

        def _undo() -> None:
            self.project.state_machine.load_state(replace(snapshot))
            self.project.touch()

        self.undo_manager.execute(Command("Delete State", _do, _undo))

    def duplicate_state(self, state_id: int) -> Optional[int]:
        """Clone a state's fields into a brand-new state and return its ID."""
        source = self.project.state_machine.get(state_id)
        if source is None:
            return None
        holder: dict[str, int] = {}

        def _do() -> None:
            holder["id"] = self.project.state_machine.add_state(
                name=f"{source.name}_COPY",
                command_id=source.command_id,
                response_id=source.response_id,
                operation_index=source.operation_index,
                response_check_index=source.response_check_index,
                next_success_id=source.next_success_id,
                next_failure_id=source.next_failure_id,
                retry_count=source.retry_count,
                timeout_sec=source.timeout_sec,
                delay_ms=source.delay_ms,
                max_response_length=source.max_response_length,
                min_response_length=source.min_response_length,
                restart_count=source.restart_count,
                restart_flag=source.restart_flag,
                preemptive_flag=source.preemptive_flag,
                description=source.description,
            )
            self.project.touch()

        def _undo() -> None:
            self.project.state_machine.remove_state(holder["id"])
            self.project.touch()

        self.undo_manager.execute(Command("Duplicate State", _do, _undo))
        return holder.get("id")

    def update_state(self, state_id: int, **fields) -> None:
        state = self.project.state_machine.get(state_id)
        if state is None:
            raise KeyError(f"No state with id {state_id}")
        old_values = {key: getattr(state, key) for key in fields}

        def _do() -> None:
            for key, value in fields.items():
                setattr(state, key, value)
            self.project.touch()

        def _undo() -> None:
            for key, value in old_values.items():
                setattr(state, key, value)
            self.project.touch()

        self.undo_manager.execute(Command("Update State", _do, _undo))

    # ── Library-backed field mutations (auto-deduplicating) ──────────────

    def set_state_command(self, state_id: int, cmd_string: str) -> None:
        new_id = self.project.commands.get_or_create(cmd_string)
        self.update_state(state_id, command_id=new_id)

    def set_state_response(self, state_id: int, res_string: str) -> None:
        new_id = self.project.responses.get_or_create(res_string)
        self.update_state(state_id, response_id=new_id)

    def set_state_operation(self, state_id: int, name: str) -> None:
        new_id = self.project.operations.get_or_create(name)
        self.update_state(state_id, operation_index=new_id)

    def set_state_response_check(self, state_id: int, name: str) -> None:
        new_id = self.project.response_checks.get_or_create(name)
        self.update_state(state_id, response_check_index=new_id)

    # ── Library CRUD (Add/Edit/Delete from a library tab) ────────────────

    def add_library_entry(self, library: str, value: str, description: str = "") -> int:
        """Add (or dedup-reuse) a Command/Response/Operation/Response-Check entry."""
        lib = getattr(self.project, library)
        existed = lib.get_id(value) is not None
        holder: dict[str, int] = {}

        def _do() -> None:
            holder["id"] = lib.get_or_create(value, description)
            self.project.touch()

        def _undo() -> None:
            if not existed:
                lib.remove(holder["id"])
            self.project.touch()

        self.undo_manager.execute(Command(f"Add {library}", _do, _undo))
        return holder["id"]

    def rename_library_entry(self, library: str, entry_id: int, value: str, description: str = "") -> None:
        """Change an existing library entry's string/description, keeping its ID."""
        lib = getattr(self.project, library)
        entry = lib.get(entry_id)
        if entry is None:
            raise KeyError(entry_id)
        old_value, old_description = entry.value, entry.description

        def _do() -> None:
            lib.update_value(entry_id, value, description)
            self.project.touch()

        def _undo() -> None:
            lib.update_value(entry_id, old_value, old_description)
            self.project.touch()

        self.undo_manager.execute(Command(f"Rename {library}", _do, _undo))

    def remove_library_entry(self, library: str, entry_id: int) -> bool:
        """Delete a library entry. Returns False (no-op) if any state still references it."""
        if self.get_references(library, entry_id):
            return False
        lib = getattr(self.project, library)
        entry = lib.get(entry_id)
        if entry is None:
            return False
        snapshot_value, snapshot_description = entry.value, entry.description

        def _do() -> None:
            lib.remove(entry_id)
            self.project.touch()

        def _undo() -> None:
            lib.load_entry(entry_id, snapshot_value, snapshot_description)
            self.project.touch()

        self.undo_manager.execute(Command(f"Delete {library}", _do, _undo))
        return True

    def add_variable(self, name: str, value: str = "", description: str = "") -> None:
        existed = name in self.project.variables

        def _do() -> None:
            self.project.variables.get_or_create(name, value, description)
            self.project.touch()

        def _undo() -> None:
            if not existed:
                self.project.variables.remove(name)
            self.project.touch()

        self.undo_manager.execute(Command("Add Variable", _do, _undo))

    def update_variable(self, name: str, value: str, description: str = "") -> None:
        entry = self.project.variables.get(name)
        if entry is None:
            raise KeyError(name)
        old_value, old_description = entry.value, entry.description

        def _do() -> None:
            self.project.variables.load_entry(name, value, description)
            self.project.touch()

        def _undo() -> None:
            self.project.variables.load_entry(name, old_value, old_description)
            self.project.touch()

        self.undo_manager.execute(Command("Update Variable", _do, _undo))

    def remove_variable(self, name: str) -> bool:
        """Delete a variable. Returns False (no-op) if any state still references it."""
        if self.get_references("variables", name):
            return False
        entry = self.project.variables.get(name)
        if entry is None:
            return False
        snapshot_value, snapshot_description = entry.value, entry.description

        def _do() -> None:
            self.project.variables.remove(name)
            self.project.touch()

        def _undo() -> None:
            self.project.variables.load_entry(name, snapshot_value, snapshot_description)
            self.project.touch()

        self.undo_manager.execute(Command("Delete Variable", _do, _undo))
        return True

    # ── Computed queries ──────────────────────────────────────────────────

    def get_previous_states(self, state_id: int) -> list[int]:
        return self.project.state_machine.get_previous_states(state_id)

    def get_references(self, library: str, entry_id) -> list[int]:
        """
        "Find References" — states that use `entry_id` from the given
        library. `library` is one of: commands, responses, operations,
        response_checks, variables.
        """
        if library == "variables":
            return [
                s.id for s in self.project.state_machine.all()
                if self._references_variable(s, entry_id)
            ]
        field_name = _LIBRARY_FIELD_MAP.get(library)
        if field_name is None:
            raise ValueError(f"Unknown library: {library}")
        return self.project.find_state_references(field_name, entry_id)

    def _references_variable(self, state, variable_name: str) -> bool:
        """Variables are referenced as {NAME} tokens inside command/response text."""
        token = "{" + variable_name + "}"
        cmd = self.project.commands.get(state.command_id) if state.command_id is not None else None
        res = self.project.responses.get(state.response_id) if state.response_id is not None else None
        return (cmd is not None and token in cmd.value) or (res is not None and token in res.value)

    # ── Undo / Redo passthrough ────────────────────────────────────────────

    def undo(self) -> None:
        self.undo_manager.undo()

    def redo(self) -> None:
        self.undo_manager.redo()

    def can_undo(self) -> bool:
        return self.undo_manager.can_undo()

    def can_redo(self) -> bool:
        return self.undo_manager.can_redo()
