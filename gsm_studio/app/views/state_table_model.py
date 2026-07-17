"""
state_table_model.py
=====================
QAbstractTableModel backed by a ProjectController's GsmProject. This is
the single source of truth the state table view renders and edits;
mutations always go through the controller so dedup/undo stay correct.
"""

from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from gsm_studio.app.controllers.project_controller import ProjectController

#: Role returning the list[str] of valid choices for combo-driven columns.
CHOICES_ROLE = Qt.ItemDataRole.UserRole + 1
#: Role returning the target state ID(s) a cell links to (int, list[int], or None).
TARGET_STATE_ID_ROLE = Qt.ItemDataRole.UserRole + 2

COL_ID = 0
COL_NAME = 1
COL_COMMAND = 2
COL_RESPONSE = 3
COL_OPERATION = 4
COL_RESPONSE_CHECK = 5
COL_PREV_STATES = 6
COL_NEXT_SUCCESS = 7
COL_NEXT_FAILURE = 8
COL_RETRY = 9
COL_TIMEOUT = 10
COL_DELAY = 11
COL_MAX_LEN = 12
COL_MIN_LEN = 13
COL_RESTART_CNT = 14
COL_RESTART_MODULE = 15
COL_PREEMPTIVE = 16
COL_DESCRIPTION = 17

STATE_TABLE_COLUMNS: list[tuple[str, int]] = [
    # (header label, default width px)
    ("State ID", 60),
    ("State Name", 140),
    ("AT Command", 160),
    ("Expected Response", 120),
    ("Operation Index", 90),
    ("Response Check Index", 90),
    ("Prev States", 90),
    ("Next Success", 90),
    ("Next Failure", 90),
    ("Retry", 50),
    ("Timeout (S)", 72),
    ("Delay (ms)", 72),
    ("Max Len", 68),
    ("Min Len", 68),
    ("Restart Cnt", 80),
    ("Rst Module", 76),
    ("Preemptive", 76),
    ("Description", 200),
]

#: Columns editable through the shared EditableComboDelegate.
COMBO_COLUMNS = (
    COL_COMMAND, COL_RESPONSE, COL_OPERATION, COL_RESPONSE_CHECK,
    COL_NEXT_SUCCESS, COL_NEXT_FAILURE,
)

_NA_LABEL = "— NA —"


def _state_label(state) -> str:
    return f"{state.id} — {state.name}"


class StateTableModel(QAbstractTableModel):
    """Renders/edits GsmProject.state_machine rows through a ProjectController."""

    def __init__(self, controller: ProjectController, parent=None) -> None:
        super().__init__(parent)
        self._controller = controller

    # ── Basic QAbstractTableModel API ───────────────────────────────────────

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._states())

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(STATE_TABLE_COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return STATE_TABLE_COLUMNS[section][0]
        return str(section + 1)

    def flags(self, index: QModelIndex):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        col = index.column()
        if col in (COL_ID, COL_PREV_STATES):
            return base
        if col in (COL_RESTART_MODULE, COL_PREEMPTIVE):
            return base | Qt.ItemFlag.ItemIsUserCheckable
        return base | Qt.ItemFlag.ItemIsEditable

    # ── Data access ──────────────────────────────────────────────────────────

    def _states(self):
        return self._controller.project.state_machine.all()

    def state_at_row(self, row: int):
        states = self._states()
        if 0 <= row < len(states):
            return states[row]
        return None

    def row_for_state_id(self, state_id: int) -> Optional[int]:
        for row, s in enumerate(self._states()):
            if s.id == state_id:
                return row
        return None

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        state = self.state_at_row(index.row())
        if state is None:
            return None
        col = index.column()

        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return self._display_value(state, col)

        if role == Qt.ItemDataRole.CheckStateRole:
            if col == COL_RESTART_MODULE:
                return Qt.CheckState.Checked if state.restart_flag else Qt.CheckState.Unchecked
            if col == COL_PREEMPTIVE:
                return Qt.CheckState.Checked if state.preemptive_flag else Qt.CheckState.Unchecked
            return None

        if role == CHOICES_ROLE:
            return self._choices_for(col)

        if role == TARGET_STATE_ID_ROLE:
            if col == COL_PREV_STATES:
                return self._controller.get_previous_states(state.id)
            if col == COL_NEXT_SUCCESS:
                return state.next_success_id
            if col == COL_NEXT_FAILURE:
                return state.next_failure_id

        return None

    def _display_value(self, state, col: int) -> Any:
        project = self._controller.project
        if col == COL_ID:
            return state.id
        if col == COL_NAME:
            return state.name
        if col == COL_COMMAND:
            entry = project.commands.get(state.command_id) if state.command_id is not None else None
            return entry.value if entry else ""
        if col == COL_RESPONSE:
            entry = project.responses.get(state.response_id) if state.response_id is not None else None
            return entry.value if entry else ""
        if col == COL_OPERATION:
            entry = project.operations.get(state.operation_index) if state.operation_index is not None else None
            return entry.value if entry else ""
        if col == COL_RESPONSE_CHECK:
            entry = (project.response_checks.get(state.response_check_index)
                     if state.response_check_index is not None else None)
            return entry.value if entry else ""
        if col == COL_PREV_STATES:
            prev_ids = self._controller.get_previous_states(state.id)
            return ", ".join(str(i) for i in prev_ids) if prev_ids else "—"
        if col == COL_NEXT_SUCCESS:
            return self._state_ref_label(state.next_success_id)
        if col == COL_NEXT_FAILURE:
            return self._state_ref_label(state.next_failure_id)
        if col == COL_RETRY:
            return state.retry_count
        if col == COL_TIMEOUT:
            return state.timeout_sec
        if col == COL_DELAY:
            return state.delay_ms
        if col == COL_MAX_LEN:
            return state.max_response_length
        if col == COL_MIN_LEN:
            return state.min_response_length
        if col == COL_RESTART_CNT:
            return state.restart_count
        if col == COL_DESCRIPTION:
            return state.description
        return None

    def _state_ref_label(self, target_id: Optional[int]) -> str:
        if target_id is None:
            return _NA_LABEL
        target = self._controller.project.state_machine.get(target_id)
        return _state_label(target) if target else _NA_LABEL

    def _choices_for(self, col: int) -> list[str]:
        project = self._controller.project
        if col == COL_COMMAND:
            return [e.value for e in project.commands.all()]
        if col == COL_RESPONSE:
            return [e.value for e in project.responses.all()]
        if col == COL_OPERATION:
            return [e.value for e in project.operations.all()]
        if col == COL_RESPONSE_CHECK:
            return [e.value for e in project.response_checks.all()]
        if col in (COL_NEXT_SUCCESS, COL_NEXT_FAILURE):
            return [_NA_LABEL] + [_state_label(s) for s in self._states()]
        return []

    # ── Editing ──────────────────────────────────────────────────────────────

    def setData(self, index: QModelIndex, value: Any, role: int = Qt.ItemDataRole.EditRole) -> bool:
        if not index.isValid():
            return False
        state = self.state_at_row(index.row())
        if state is None:
            return False
        col = index.column()

        if role == Qt.ItemDataRole.CheckStateRole:
            checked = value == Qt.CheckState.Checked
            if col == COL_RESTART_MODULE:
                self._controller.update_state(state.id, restart_flag=checked)
            elif col == COL_PREEMPTIVE:
                self._controller.update_state(state.id, preemptive_flag=checked)
            else:
                return False
            self.dataChanged.emit(index, index)
            return True

        if role != Qt.ItemDataRole.EditRole:
            return False

        text = str(value)
        try:
            if col == COL_NAME:
                self._controller.update_state(state.id, name=text)
            elif col == COL_COMMAND:
                self._controller.set_state_command(state.id, text)
            elif col == COL_RESPONSE:
                self._controller.set_state_response(state.id, text)
            elif col == COL_OPERATION:
                self._controller.set_state_operation(state.id, text)
            elif col == COL_RESPONSE_CHECK:
                self._controller.set_state_response_check(state.id, text)
            elif col == COL_NEXT_SUCCESS:
                self._controller.update_state(state.id, next_success_id=self._resolve_state_ref(text))
            elif col == COL_NEXT_FAILURE:
                self._controller.update_state(state.id, next_failure_id=self._resolve_state_ref(text))
            elif col == COL_RETRY:
                self._controller.update_state(state.id, retry_count=int(text))
            elif col == COL_TIMEOUT:
                self._controller.update_state(state.id, timeout_sec=int(text))
            elif col == COL_DELAY:
                self._controller.update_state(state.id, delay_ms=int(text))
            elif col == COL_MAX_LEN:
                self._controller.update_state(state.id, max_response_length=int(text))
            elif col == COL_MIN_LEN:
                self._controller.update_state(state.id, min_response_length=int(text))
            elif col == COL_RESTART_CNT:
                self._controller.update_state(state.id, restart_count=int(text))
            elif col == COL_DESCRIPTION:
                self._controller.update_state(state.id, description=text)
            else:
                return False
        except (ValueError, KeyError):
            return False

        self.dataChanged.emit(index, index)
        if col in (COL_NEXT_SUCCESS, COL_NEXT_FAILURE):
            last_row = self.rowCount() - 1
            if last_row >= 0:
                self.dataChanged.emit(self.index(0, COL_PREV_STATES), self.index(last_row, COL_PREV_STATES))
        return True

    def _resolve_state_ref(self, text: str) -> Optional[int]:
        if text == _NA_LABEL or not text:
            return None
        prefix = text.split(" — ", 1)[0].strip()
        return int(prefix)

    # ── Refresh ──────────────────────────────────────────────────────────────

    def refresh(self) -> None:
        """Full reset — use after Add/Delete/Duplicate/Undo/Redo/New/Open/Import."""
        self.beginResetModel()
        self.endResetModel()
