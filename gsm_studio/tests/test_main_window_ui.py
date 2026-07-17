"""
UI-level tests for MainWindow — drives real Qt widgets via pytest-qt to
prove the Section 1.6 wiring (Add/Delete/Duplicate/Undo/Redo/Save/Open)
actually works end-to-end, not just the underlying controller.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from gsm_studio.app.views.main_window import MainWindow


def test_add_state_button_adds_a_visible_row(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window._state_model.rowCount() == 0

    window._center._btn_add.click()

    assert window._state_model.rowCount() == 1
    assert window._state_model.state_at_row(0).name == "NEW_STATE"


def test_selecting_row_updates_inspector(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window._center._btn_add.click()
    window._center.table_view.selectRow(0)

    assert window._inspector._detail_labels["State Name"].text() == "NEW_STATE"


def test_delete_button_removes_selected_row(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window._center._btn_add.click()
    window._center.table_view.selectRow(0)

    window._center._btn_del.click()

    assert window._state_model.rowCount() == 0


def test_duplicate_button_clones_selected_row(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window._center._btn_add.click()
    window._center.table_view.selectRow(0)

    window._center._btn_dup.click()

    assert window._state_model.rowCount() == 2
    assert window._state_model.state_at_row(1).name == "NEW_STATE_COPY"


def test_undo_redo_actions_reflect_real_add_state(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.act_undo.isEnabled() is False

    window._center._btn_add.click()
    assert window._state_model.rowCount() == 1
    assert window.act_undo.isEnabled() is True

    window.act_undo.trigger()
    assert window._state_model.rowCount() == 0
    assert window.act_redo.isEnabled() is True

    window.act_redo.trigger()
    assert window._state_model.rowCount() == 1


def test_inspector_hyperlink_click_navigates_and_selects_row(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window._center._btn_add.click()   # state 0
    window._center._btn_add.click()   # state 1
    window._controller.update_state(0, next_success_id=1)
    window._refresh_all()

    table = window._center.table_view
    table.selectRow(0)

    qtbot.mouseClick(window._inspector._link_success, Qt.MouseButton.LeftButton)

    assert table.currentIndex().row() == 1


def test_library_add_button_creates_command_entry(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)

    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("AT+CSQ", True))

    window._center.library_footer_button("COMMANDS", "add").click()

    assert len(window._controller.project.commands) == 1
    assert window._controller.project.commands.get_id("AT+CSQ") is not None


def test_library_delete_button_removes_unreferenced_command(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)

    window._controller.add_library_entry("commands", "AT+CSQ")
    window._refresh_all()
    window._center._lib_table_views["COMMANDS"].selectRow(0)

    window._center.library_footer_button("COMMANDS", "delete").click()

    assert len(window._controller.project.commands) == 0


def test_library_delete_button_blocked_when_command_is_referenced(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)

    window._center._btn_add.click()  # add a state
    window._controller.set_state_command(0, "AT+CSQ")
    window._refresh_all()
    window._center._lib_table_views["COMMANDS"].selectRow(0)

    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    window._center.library_footer_button("COMMANDS", "delete").click()

    assert len(window._controller.project.commands) == 1


def test_library_edit_button_renames_response_entry(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)

    window._controller.add_library_entry("responses", "OK")
    window._refresh_all()
    window._center._lib_table_views["RESPONSES"].selectRow(0)

    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("READY", True))
    window._center.library_footer_button("RESPONSES", "edit").click()

    entry_id = window._controller.project.responses.get_id("READY")
    assert entry_id is not None
    assert len(window._controller.project.responses) == 1


def test_library_add_button_creates_variable(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)

    responses = iter([("SERVER_IP", True), ("192.168.1.1", True)])
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: next(responses))

    window._center.library_footer_button("VARIABLES", "add").click()

    assert window._controller.project.variables.get("SERVER_IP").value == "192.168.1.1"


def test_save_then_open_round_trips_through_real_dialogs(qtbot, tmp_path, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)

    window._center._btn_add.click()
    window._controller.project.meta.project_name = "UI Round Trip Test"

    save_path = tmp_path / "ui_project.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(save_path), ""))
    window.act_save_as.trigger()

    assert save_path.exists()

    window.act_new.trigger()
    assert window._state_model.rowCount() == 0

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(save_path), ""))
    window.act_open.trigger()

    assert window._state_model.rowCount() == 1
    assert window._controller.project.meta.project_name == "UI Round Trip Test"
