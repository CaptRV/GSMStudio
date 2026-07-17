"""Unit tests for gsm_studio.app.views.state_table_model — data/edit/choices, no widgets needed."""

from PySide6.QtCore import Qt

from gsm_studio.app.controllers.project_controller import ProjectController
from gsm_studio.app.views.state_table_model import (
    StateTableModel,
    CHOICES_ROLE,
    TARGET_STATE_ID_ROLE,
    COL_NAME,
    COL_COMMAND,
    COL_NEXT_SUCCESS,
    COL_RETRY,
    COL_RESTART_MODULE,
    COL_PREV_STATES,
)


def _model_with_two_states():
    ctrl = ProjectController()
    s0 = ctrl.add_state("ECHO_OFF")
    s1 = ctrl.add_state("SIGNAL_QUALITY")
    model = StateTableModel(ctrl)
    return ctrl, model, s0, s1


def test_row_and_column_counts():
    _ctrl, model, _s0, _s1 = _model_with_two_states()
    assert model.rowCount() == 2
    assert model.columnCount() == 18


def test_display_role_shows_command_string_after_edit():
    ctrl, model, s0, _s1 = _model_with_two_states()
    ctrl.set_state_command(s0, "ATE0")

    index = model.index(0, COL_COMMAND)
    assert model.data(index, Qt.ItemDataRole.DisplayRole) == "ATE0"


def test_set_data_on_command_column_creates_library_entry():
    ctrl, model, s0, _s1 = _model_with_two_states()
    index = model.index(0, COL_COMMAND)

    ok = model.setData(index, "AT+CGATT", Qt.ItemDataRole.EditRole)

    assert ok is True
    assert ctrl.project.commands.get_id("AT+CGATT") is not None
    assert ctrl.project.state_machine.get(s0).command_id == ctrl.project.commands.get_id("AT+CGATT")


def test_set_data_on_name_column_updates_state():
    ctrl, model, s0, _s1 = _model_with_two_states()
    index = model.index(0, COL_NAME)

    model.setData(index, "RENAMED", Qt.ItemDataRole.EditRole)

    assert ctrl.project.state_machine.get(s0).name == "RENAMED"


def test_set_data_next_success_resolves_state_reference():
    ctrl, model, s0, s1 = _model_with_two_states()
    choices = model.data(model.index(0, COL_NEXT_SUCCESS), CHOICES_ROLE)
    target_choice = next(c for c in choices if c.startswith(f"{s1} —"))

    model.setData(model.index(0, COL_NEXT_SUCCESS), target_choice, Qt.ItemDataRole.EditRole)

    assert ctrl.project.state_machine.get(s0).next_success_id == s1


def test_prev_states_target_role_reflects_links():
    ctrl, model, s0, s1 = _model_with_two_states()
    ctrl.update_state(s0, next_success_id=s1)

    target = model.data(model.index(1, COL_PREV_STATES), TARGET_STATE_ID_ROLE)
    assert target == [s0]


def test_checkbox_column_toggles_restart_flag():
    ctrl, model, s0, _s1 = _model_with_two_states()
    index = model.index(0, COL_RESTART_MODULE)

    model.setData(index, Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)

    assert ctrl.project.state_machine.get(s0).restart_flag is True
    assert model.data(index, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked


def test_invalid_numeric_input_is_rejected():
    ctrl, model, s0, _s1 = _model_with_two_states()
    index = model.index(0, COL_RETRY)

    ok = model.setData(index, "not-a-number", Qt.ItemDataRole.EditRole)

    assert ok is False
    assert ctrl.project.state_machine.get(s0).retry_count == 0


def test_row_for_state_id_and_state_at_row():
    _ctrl, model, s0, s1 = _model_with_two_states()
    assert model.row_for_state_id(s1) == 1
    assert model.state_at_row(0).id == s0
