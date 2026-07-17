"""
main_window.py
==============
Application MainWindow.

Assembles:
  • Menu bar   — File / Edit / View / Project / Tools / Import-Export / Help
  • Toolbar    — primary actions + Active-Profile selector
  • Left dock  — NavigationPanel  (nav list + project info + binary size)
  • Center     — CenterPanel      (state table + library tabs + graph)
  • Right dock — InspectorPanel   (state details + links + params + tree)
  • Status bar — validation status · project path · ready indicator

All data mutations are delegated to a ProjectController; this class owns
layout, wiring, and presentation only.
"""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import Qt, QSettings, QSize, QModelIndex
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QMainWindow, QDockWidget, QWidget, QToolBar,
    QLabel, QComboBox, QSizePolicy,
    QFrame, QToolButton, QMessageBox, QFileDialog, QInputDialog,
)

from gsm_studio.app.views.panels import NavigationPanel, InspectorPanel
from gsm_studio.app.views.center_panel import CenterPanel
from gsm_studio.app.views.state_table_model import (
    StateTableModel,
    COL_COMMAND, COL_RESPONSE, COL_OPERATION, COL_RESPONSE_CHECK,
    COL_NEXT_SUCCESS, COL_NEXT_FAILURE,
)
from gsm_studio.app.views.delegates import EditableComboDelegate
from gsm_studio.app.controllers.project_controller import ProjectController
from gsm_studio.app.importers.json_importer import JsonImportError
from gsm_studio.app.binary.deserializer import BinaryDeserializationError
from gsm_studio.app.binary.serializer import BinarySerializationError
from gsm_studio.app.services.project_service import (
    save_project_json, load_project_json,
    export_project_binary, import_project_binary,
    estimate_binary_size,
)

log = logging.getLogger(__name__)

_WINDOW_TITLE   = "GSM State Machine Studio"
_SETTINGS_GROUP = "MainWindow"

#: Library tab label -> ProjectController/GsmProject library attribute name.
_TAB_TO_LIBRARY = {
    "COMMANDS": "commands",
    "RESPONSES": "responses",
    "RESPONSE CKS": "response_checks",
    "VARIABLES": "variables",
}
_LIBRARY_SINGULAR_LABEL = {
    "commands": "Command",
    "responses": "Response",
    "response_checks": "Response Check",
}


class MainWindow(QMainWindow):
    """
    Top-level application window, wired to a ProjectController.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._project_path: Optional[str] = None
        self._modified: bool = False
        self._controller = ProjectController()

        self._build_window()
        self._create_actions()
        self._build_menu_bar()
        self._build_toolbar()
        self._build_left_dock()
        self._build_right_dock()
        self._build_central_widget()
        self._build_status_bar()
        self._connect_internal_signals()
        self._restore_layout()
        self._refresh_all()

        log.debug("MainWindow fully built.")

    # ═════════════════════════════════════════════════════════════════════
    # Construction helpers
    # ═════════════════════════════════════════════════════════════════════

    def _build_window(self) -> None:
        self.setWindowTitle(_WINDOW_TITLE)
        self.setMinimumSize(1280, 780)
        self.resize(1620, 960)
        self.setDockOptions(
            QMainWindow.DockOption.AnimatedDocks |
            QMainWindow.DockOption.AllowTabbedDocks
        )
        self.setDockNestingEnabled(True)

    # ── Actions ────────────────────────────────────────────────────────────

    def _create_actions(self) -> None:
        """Create all QActions (shared between menu and toolbar)."""

        def _a(label: str, shortcut: str = "", tip: str = "",
               slot=None) -> QAction:
            act = QAction(label, self)
            if shortcut:
                act.setShortcut(QKeySequence(shortcut))
            if tip:
                act.setStatusTip(tip)
                act.setToolTip(tip)
            if slot:
                act.triggered.connect(slot)
            return act

        # File
        self.act_new      = _a("New",         "Ctrl+N",       "Create new project",       self._on_new)
        self.act_open     = _a("Open…",       "Ctrl+O",       "Open project file",        self._on_open)
        self.act_save     = _a("Save",        "Ctrl+S",       "Save project",             self._on_save)
        self.act_save_as  = _a("Save As…",    "Ctrl+Shift+S", "Save project as…",         self._on_save_as)
        self.act_exit     = _a("Exit",        "Ctrl+Q",       "Exit application",         self.close)

        # Import / Export
        self.act_import_json   = _a("Import JSON…",         "",  "Import project from JSON",       self._on_open)
        self.act_import_bin    = _a("Import Binary…",       "",  "Import project from gsmConfig.bin", self._on_import_binary)
        self.act_export_json   = _a("Export JSON…",         "",  "Export project to JSON",          self._on_export_json)
        self.act_export_bin    = _a("Export Binary…",       "",  "Generate gsmConfig.bin",           self._on_export_binary)
        self.act_export_tree   = _a("Export HTML Tree…",    "",  "Export state tree as HTML",        self._on_not_implemented)
        self.act_export_text   = _a("Export Text Report…",  "",  "Export human-readable report",     self._on_not_implemented)

        # Edit
        self.act_undo     = _a("Undo",        "Ctrl+Z",       "Undo last action",         self._on_undo)
        self.act_redo     = _a("Redo",        "Ctrl+Y",       "Redo last action",         self._on_redo)

        # State operations
        self.act_add_state  = _a("Add State",   "Ctrl+Shift+A", "Add a new state",         self._on_add_state)
        self.act_del_state  = _a("Delete State","Delete",        "Delete selected state",  self._on_delete_state)
        self.act_dup_state  = _a("Duplicate",   "Ctrl+D",        "Duplicate selected state", self._on_duplicate_state)

        # Validation
        self.act_validate   = _a("Validate",    "F5",  "Run validation checks",       self._on_not_implemented)
        self.act_preview    = _a("Preview HTML","F6",  "Preview HTML tree in browser", self._on_not_implemented)

        # View
        self.act_toggle_left  = _a("Toggle Navigation",  "Alt+1",  "Show/hide left panel")
        self.act_toggle_right = _a("Toggle Inspector",   "Alt+2",  "Show/hide right panel")
        self.act_toggle_left.setCheckable(True)
        self.act_toggle_left.setChecked(True)
        self.act_toggle_right.setCheckable(True)
        self.act_toggle_right.setChecked(True)

        # About
        self.act_about = _a("About…", "", "About GSM State Machine Studio",
                            self._on_about)

    # ── Menu bar ───────────────────────────────────────────────────────────

    def _build_menu_bar(self) -> None:
        mb = self.menuBar()

        # ── File ──
        m_file = mb.addMenu("File")
        m_file.addAction(self.act_new)
        m_file.addAction(self.act_open)
        m_file.addSeparator()
        m_file.addAction(self.act_save)
        m_file.addAction(self.act_save_as)
        m_file.addSeparator()
        m_file.addAction(self.act_exit)

        # ── Edit ──
        m_edit = mb.addMenu("Edit")
        m_edit.addAction(self.act_undo)
        m_edit.addAction(self.act_redo)
        m_edit.addSeparator()
        m_edit.addAction(self.act_add_state)
        m_edit.addAction(self.act_del_state)
        m_edit.addAction(self.act_dup_state)

        # ── View ──
        m_view = mb.addMenu("View")
        m_view.addAction(self.act_toggle_left)
        m_view.addAction(self.act_toggle_right)
        m_view.addSeparator()
        m_reset = m_view.addAction("Reset Layout")
        m_reset.triggered.connect(self._reset_layout)

        # ── Project ──
        m_proj = mb.addMenu("Project")
        m_proj.addAction(self.act_validate)
        m_proj.addAction(self.act_preview)
        m_proj.addSeparator()
        m_proj.addAction("Project Settings…")

        # ── Import/Export ──
        m_io = mb.addMenu("Import/Export")
        m_io.addSection("Import")
        m_io.addAction(self.act_import_json)
        m_io.addAction(self.act_import_bin)
        m_io.addSeparator()
        m_io.addSection("Export")
        m_io.addAction(self.act_export_json)
        m_io.addAction(self.act_export_bin)
        m_io.addAction(self.act_export_tree)
        m_io.addAction(self.act_export_text)

        # ── Validation ──
        m_val = mb.addMenu("Validation")
        m_val.addAction(self.act_validate)
        m_val.addAction("Clear Results")

        # ── Help ──
        m_help = mb.addMenu("Help")
        m_help.addAction(self.act_about)

    # ── Toolbar ────────────────────────────────────────────────────────────

    def _build_toolbar(self) -> None:
        tb = QToolBar("Main Toolbar", self)
        tb.setObjectName("mainToolbar")
        tb.setMovable(False)
        tb.setIconSize(QSize(16, 16))
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, tb)

        # ── File group ──
        for act, label in [
            (self.act_new,     "⊞ New"),
            (self.act_open,    "📂 Open"),
            (self.act_save,    "💾 Save"),
            (self.act_save_as, "⊘ Save As"),
        ]:
            act.setText(label)
            tb.addAction(act)

        tb.addSeparator()

        # ── Import / Export ──
        self.act_import_json.setText("⬆ Import")
        tb.addAction(self.act_import_json)
        self.act_export_bin.setText("⬇ Export")
        tb.addAction(self.act_export_bin)

        tb.addSeparator()

        # ── Generate ──
        gen_act = QAction("⚙ Generate", self)
        gen_act.setToolTip("Generate outputs (binary, HTML tree, report)")
        gen_act.triggered.connect(self._on_not_implemented)
        tb.addAction(gen_act)

        tb.addSeparator()

        # ── Validation / Preview ──
        self.act_validate.setText("✔ Validate")
        self.act_preview.setText("👁 Preview")
        tb.addAction(self.act_validate)
        tb.addAction(self.act_preview)

        tb.addSeparator()

        # ── Undo / Redo ──
        self.act_undo.setText("↩ Undo")
        self.act_redo.setText("↪ Redo")
        tb.addAction(self.act_undo)
        tb.addAction(self.act_redo)

        # ── Right-aligned: Active Profile ──
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding,
                             QSizePolicy.Policy.Preferred)
        tb.addWidget(spacer)

        lbl_profile = QLabel("  Active Profile: ")
        lbl_profile.setStyleSheet("color: #888888; font-size: 12px;")
        tb.addWidget(lbl_profile)

        self._profile_combo = QComboBox()
        self._profile_combo.addItem("Default")
        self._profile_combo.setFixedWidth(160)
        self._profile_combo.setToolTip(
            "Active GSM module profile — affects binary export")
        tb.addWidget(self._profile_combo)

        # Light / dark toggle placeholder
        for icon, tip in [("☀", "Light theme"), ("🌙", "Dark theme")]:
            btn = QToolButton()
            btn.setText(f"  {icon}  ")
            btn.setToolTip(tip)
            btn.setFixedSize(32, 28)
            btn.setStyleSheet(
                "QToolButton { background:transparent; border:none; "
                "color:#888888; font-size:14px; }"
                "QToolButton:hover { color:#ffffff; }")
            tb.addWidget(btn)

        tb.addWidget(QLabel("  "))   # right-side padding

    # ── Left dock ──────────────────────────────────────────────────────────

    def _build_left_dock(self) -> None:
        self._nav_panel = NavigationPanel()

        self._left_dock = QDockWidget("Navigation", self)
        self._left_dock.setObjectName("leftDock")
        self._left_dock.setWidget(self._nav_panel)
        self._left_dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea |
            Qt.DockWidgetArea.RightDockWidgetArea
        )
        self._left_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable |
            QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self._left_dock.setMinimumWidth(200)
        self._left_dock.setMaximumWidth(300)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._left_dock)

        self._left_dock.visibilityChanged.connect(
            self.act_toggle_left.setChecked)
        self.act_toggle_left.triggered.connect(
            self._left_dock.setVisible)

    # ── Right dock ─────────────────────────────────────────────────────────

    def _build_right_dock(self) -> None:
        self._inspector = InspectorPanel()

        self._right_dock = QDockWidget("Inspector", self)
        self._right_dock.setObjectName("rightDock")
        self._right_dock.setWidget(self._inspector)
        self._right_dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea |
            Qt.DockWidgetArea.RightDockWidgetArea
        )
        self._right_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable |
            QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self._right_dock.setMinimumWidth(270)
        self._right_dock.setMaximumWidth(380)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._right_dock)

        self._right_dock.visibilityChanged.connect(
            self.act_toggle_right.setChecked)
        self.act_toggle_right.triggered.connect(
            self._right_dock.setVisible)

    # ── Central widget ─────────────────────────────────────────────────────

    def _build_central_widget(self) -> None:
        self._center = CenterPanel()
        self.setCentralWidget(self._center)

        self._state_model = StateTableModel(self._controller)
        table = self._center.table_view
        table.setModel(self._state_model)

        combo_delegate = EditableComboDelegate(self)
        for col in (COL_COMMAND, COL_RESPONSE, COL_OPERATION, COL_RESPONSE_CHECK,
                    COL_NEXT_SUCCESS, COL_NEXT_FAILURE):
            table.setItemDelegateForColumn(col, combo_delegate)

        table.selectionModel().currentRowChanged.connect(self._on_table_selection_changed)
        self._state_model.dataChanged.connect(self._on_state_model_changed)

    # ── Status bar ─────────────────────────────────────────────────────────

    def _build_status_bar(self) -> None:
        sb = self.statusBar()
        sb.setObjectName("mainStatusBar")

        # Validation status
        self._sb_validation = QLabel("Validation: ✔ No Errors")
        self._sb_validation.setStyleSheet("color: #4caf50; padding: 0 10px;")
        sb.addPermanentWidget(_vsep_status())
        sb.addWidget(self._sb_validation)

        # Project path
        sb.addPermanentWidget(_vsep_status())
        self._sb_project = QLabel("Project: Untitled")
        self._sb_project.setStyleSheet("color: #666666; padding: 0 8px;")
        sb.addPermanentWidget(self._sb_project)

        # Ready / Modified indicator
        sb.addPermanentWidget(_vsep_status())
        self._sb_ready = QLabel("Ready")
        self._sb_ready.setStyleSheet("color: #888888; padding: 0 10px;")
        sb.addPermanentWidget(self._sb_ready)

        sb.showMessage("Project loaded successfully.", 4000)

    # ── Signal wiring ──────────────────────────────────────────────────────

    def _connect_internal_signals(self) -> None:
        self._nav_panel.nav_item_selected.connect(self._on_nav_selected)

        self._inspector.state_link_clicked.connect(self._navigate_to_state)
        self._center.state_ref_clicked.connect(self._navigate_to_state)

        self._center.add_state_clicked.connect(self._on_add_state)
        self._center.delete_state_clicked.connect(self._on_delete_state)
        self._center.duplicate_state_clicked.connect(self._on_duplicate_state)
        self._center.move_up_clicked.connect(self._on_move_not_implemented)
        self._center.move_down_clicked.connect(self._on_move_not_implemented)

        self._center.library_add_clicked.connect(self._on_library_add)
        self._center.library_edit_clicked.connect(self._on_library_edit)
        self._center.library_delete_clicked.connect(self._on_library_delete)

    # ═════════════════════════════════════════════════════════════════════
    # Layout persistence
    # ═════════════════════════════════════════════════════════════════════

    def _save_layout(self) -> None:
        settings = QSettings()
        settings.beginGroup(_SETTINGS_GROUP)
        settings.setValue("geometry",   self.saveGeometry())
        settings.setValue("windowState", self.saveState())
        settings.endGroup()

    def _restore_layout(self) -> None:
        settings = QSettings()
        settings.beginGroup(_SETTINGS_GROUP)
        geom  = settings.value("geometry")
        state = settings.value("windowState")
        settings.endGroup()
        if geom:
            self.restoreGeometry(geom)
        if state:
            self.restoreState(state)

    def _reset_layout(self) -> None:
        self._left_dock.setVisible(True)
        self._right_dock.setVisible(True)
        self.resize(1620, 960)

    # ═════════════════════════════════════════════════════════════════════
    # Data refresh helpers
    # ═════════════════════════════════════════════════════════════════════

    def _refresh_all(self) -> None:
        """Full refresh — call after Add/Delete/Duplicate/Undo/Redo/New/Open/Import."""
        self._state_model.refresh()
        self._sync_undo_redo_actions()
        self._update_project_info_panel()
        self._refresh_library_tabs()
        self._inspector.clear_state()

    def _on_state_model_changed(self, *_args) -> None:
        """Lightweight refresh for in-place table edits (no full model reset)."""
        self._sync_undo_redo_actions()
        self._update_project_info_panel()
        self._refresh_library_tabs()

        current = self._center.table_view.currentIndex()
        if current.isValid():
            state = self._state_model.state_at_row(current.row())
            if state is not None:
                self._inspector.update_from_state(self._state_to_inspector_dict(state))

    def _sync_undo_redo_actions(self) -> None:
        self.act_undo.setEnabled(self._controller.can_undo())
        self.act_redo.setEnabled(self._controller.can_redo())

    def _update_project_info_panel(self) -> None:
        project = self._controller.project
        self.set_project_info({
            "Project Name": project.meta.project_name,
            "Description": project.meta.description or "—",
            "Version": project.meta.app_version,
            "Entry State": (str(project.state_machine.entry_state_id)
                            if project.state_machine.entry_state_id is not None else "—"),
            "Total States": str(len(project.state_machine)),
            "Total Commands": str(len(project.commands)),
            "Total Responses": str(len(project.responses)),
            "Last Modified": project.meta.modified,
        })

        sizes = estimate_binary_size(project)
        self.set_binary_size({
            "Header": f"{sizes['header']} bytes",
            "Commands": f"{sizes['commands']} bytes",
            "Responses": f"{sizes['responses']} bytes",
            "States": f"{sizes['states']} bytes",
            "Total": f"{sizes['total']} bytes",
        })

        self._center.set_state_count(len(project.state_machine))

    def _refresh_library_tabs(self) -> None:
        ctrl = self._controller
        self._center.set_library_rows("COMMANDS", [
            [str(e.id), e.value, e.description, str(len(ctrl.get_references("commands", e.id)))]
            for e in ctrl.project.commands.all()
        ])
        self._center.set_library_rows("RESPONSES", [
            [str(e.id), e.value, e.description, str(len(ctrl.get_references("responses", e.id)))]
            for e in ctrl.project.responses.all()
        ])
        self._center.set_library_rows("RESPONSE CKS", [
            [str(e.id), e.value, e.description, str(len(ctrl.get_references("response_checks", e.id)))]
            for e in ctrl.project.response_checks.all()
        ])
        self._center.set_library_rows("VARIABLES", [
            [v.name, v.value, v.description, str(len(ctrl.get_references("variables", v.name)))]
            for v in ctrl.project.variables.all()
        ])

    def _current_state_id(self) -> Optional[int]:
        sel = self._center.table_view.selectionModel()
        if sel is None or not sel.hasSelection():
            return None
        row = sel.currentIndex().row()
        state = self._state_model.state_at_row(row)
        return state.id if state else None

    def _state_to_inspector_dict(self, state) -> dict:
        project = self._controller.project

        def _lib_value(library, entry_id):
            if entry_id is None:
                return None
            entry = library.get(entry_id)
            return entry.value if entry else None

        def _state_ref(target_id):
            if target_id is None:
                return None
            target = project.state_machine.get(target_id)
            return {"id": target.id, "name": target.name} if target else None

        prev_states = []
        for pid in self._controller.get_previous_states(state.id):
            p = project.state_machine.get(pid)
            if p:
                prev_states.append({"id": p.id, "name": p.name})

        return {
            "state_id": state.id,
            "name": state.name,
            "command": _lib_value(project.commands, state.command_id),
            "response": _lib_value(project.responses, state.response_id),
            "operation_index": _lib_value(project.operations, state.operation_index),
            "response_check_index": _lib_value(project.response_checks, state.response_check_index),
            "prev_states": prev_states,
            "next_success": _state_ref(state.next_success_id),
            "next_failure": _state_ref(state.next_failure_id),
            "retry_count": state.retry_count,
            "timeout_sec": state.timeout_sec,
            "delay_ms": state.delay_ms,
            "max_response_length": state.max_response_length,
            "min_response_length": state.min_response_length,
            "restart_count": state.restart_count,
            "restart_flag": state.restart_flag,
            "preemptive_flag": state.preemptive_flag,
            "description": state.description,
        }

    def _navigate_to_state(self, state_id: int) -> None:
        row = self._state_model.row_for_state_id(state_id)
        if row is None:
            self.statusBar().showMessage(f"State {state_id} not found", 3000)
            return
        table = self._center.table_view
        idx = table.model().index(row, 0)
        table.setCurrentIndex(idx)
        table.scrollTo(idx)
        self.statusBar().showMessage(f"Navigated to state {state_id}", 2000)

    # ═════════════════════════════════════════════════════════════════════
    # Slots
    # ═════════════════════════════════════════════════════════════════════

    def _on_nav_selected(self, label: str) -> None:
        log.debug("Nav selected: %s", label)
        self.statusBar().showMessage(f"View: {label}", 2000)

    def _on_table_selection_changed(self, current: QModelIndex, previous: QModelIndex) -> None:
        state = self._state_model.state_at_row(current.row()) if current.isValid() else None
        if state is None:
            self._inspector.clear_state()
            return
        self._inspector.update_from_state(self._state_to_inspector_dict(state))

    def _on_add_state(self) -> None:
        state_id = self._controller.add_state("NEW_STATE")
        self._refresh_all()
        self._navigate_to_state(state_id)
        self.statusBar().showMessage(f"Added state {state_id}", 3000)

    def _on_delete_state(self) -> None:
        state_id = self._current_state_id()
        if state_id is None:
            self.statusBar().showMessage("Select a state to delete", 3000)
            return
        self._controller.delete_state(state_id)
        self._refresh_all()
        self.statusBar().showMessage(f"Deleted state {state_id}", 3000)

    def _on_duplicate_state(self) -> None:
        state_id = self._current_state_id()
        if state_id is None:
            self.statusBar().showMessage("Select a state to duplicate", 3000)
            return
        new_id = self._controller.duplicate_state(state_id)
        self._refresh_all()
        if new_id is not None:
            self._navigate_to_state(new_id)
        self.statusBar().showMessage(f"Duplicated state {state_id} → {new_id}", 3000)

    def _on_library_add(self, tab_name: str) -> None:
        library = _TAB_TO_LIBRARY[tab_name]

        if library == "variables":
            name, ok = QInputDialog.getText(self, "Add Variable", "Variable name:")
            if not ok or not name.strip():
                return
            value, ok = QInputDialog.getText(self, "Add Variable", "Value:")
            if not ok:
                value = ""
            self._controller.add_variable(name.strip(), value)
        else:
            label = _LIBRARY_SINGULAR_LABEL[library]
            value, ok = QInputDialog.getText(self, f"Add {label}", f"{label} string:")
            if not ok or not value.strip():
                return
            self._controller.add_library_entry(library, value.strip())

        self._refresh_all()
        self.statusBar().showMessage(f"Added to {tab_name.title()}", 3000)

    def _on_library_edit(self, tab_name: str) -> None:
        row = self._center.selected_library_row(tab_name)
        if row is None:
            self.statusBar().showMessage("Select an entry to edit", 3000)
            return
        key = self._center.library_row_key(tab_name, row)
        library = _TAB_TO_LIBRARY[tab_name]

        if library == "variables":
            entry = self._controller.project.variables.get(key)
            if entry is None:
                return
            value, ok = QInputDialog.getText(
                self, "Edit Variable", f"Value for {{{key}}}:", text=entry.value)
            if not ok:
                return
            self._controller.update_variable(key, value, entry.description)
        else:
            entry_id = int(key)
            lib = getattr(self._controller.project, library)
            entry = lib.get(entry_id)
            if entry is None:
                return
            label = _LIBRARY_SINGULAR_LABEL[library]
            value, ok = QInputDialog.getText(
                self, f"Edit {label}", f"{label} string:", text=entry.value)
            if not ok or not value.strip():
                return
            self._controller.rename_library_entry(library, entry_id, value.strip(), entry.description)

        self._refresh_all()
        self.statusBar().showMessage(f"Updated {tab_name.title()} entry", 3000)

    def _on_library_delete(self, tab_name: str) -> None:
        row = self._center.selected_library_row(tab_name)
        if row is None:
            self.statusBar().showMessage("Select an entry to delete", 3000)
            return
        key = self._center.library_row_key(tab_name, row)
        library = _TAB_TO_LIBRARY[tab_name]

        if library == "variables":
            removed = self._controller.remove_variable(key)
        else:
            removed = self._controller.remove_library_entry(library, int(key))

        if not removed:
            QMessageBox.warning(
                self, "Cannot Delete",
                "This entry is still used by one or more states. "
                "Remove those references first.")
            return

        self._refresh_all()
        self.statusBar().showMessage(f"Deleted {tab_name.title()} entry", 3000)

    def _on_move_not_implemented(self) -> None:
        self.statusBar().showMessage(
            "Reordering rows isn't implemented yet — state IDs stay permanent regardless of display order", 4000)

    def _on_not_implemented(self) -> None:
        self.statusBar().showMessage("Not implemented yet — planned for a later phase", 3000)

    def _on_new(self) -> None:
        self._controller.new_project()
        self._project_path = None
        self._refresh_all()
        self._update_title("Untitled Project")
        self.statusBar().showMessage("New project created.", 3000)

    def _on_open(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open Project", "", "GSM Project (*.json)")
        if not path:
            return
        try:
            project = load_project_json(path)
        except JsonImportError as exc:
            QMessageBox.critical(self, "Open Failed", str(exc))
            return
        self._controller.load_project(project)
        self._project_path = path
        self._refresh_all()
        self._update_title(project.meta.project_name)
        self.statusBar().showMessage(f"Opened {path}", 3000)

    def _on_save(self) -> None:
        if not self._project_path:
            self._on_save_as()
            return
        save_project_json(self._controller.project, self._project_path)
        self.statusBar().showMessage(f"Saved {self._project_path}", 3000)

    def _on_save_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save Project As", "", "GSM Project (*.json)")
        if not path:
            return
        save_project_json(self._controller.project, path)
        self._project_path = path
        self._update_title(self._controller.project.meta.project_name)
        self.statusBar().showMessage(f"Saved {path}", 3000)

    def _on_export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON", "", "GSM Project (*.json)")
        if not path:
            return
        save_project_json(self._controller.project, path)
        self.statusBar().showMessage(f"Exported JSON to {path}", 3000)

    def _on_import_binary(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Binary", "", "GSM Config Binary (*.bin)")
        if not path:
            return
        try:
            project = import_project_binary(path)
        except BinaryDeserializationError as exc:
            QMessageBox.critical(self, "Import Failed", str(exc))
            return
        self._controller.load_project(project)
        self._project_path = None
        self._refresh_all()
        self._update_title(project.meta.project_name)
        self.statusBar().showMessage(
            f"Imported {path} (state names are not stored in the binary format — shown as STATE_<id>)", 4000)

    def _on_export_binary(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Binary", "", "GSM Config Binary (*.bin)")
        if not path:
            return
        try:
            export_project_binary(self._controller.project, path)
        except BinarySerializationError as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))
            return
        self.statusBar().showMessage(f"Exported binary to {path}", 3000)

    def _on_undo(self) -> None:
        self._controller.undo()
        self._refresh_all()
        self.statusBar().showMessage("Undo", 2000)

    def _on_redo(self) -> None:
        self._controller.redo()
        self._refresh_all()
        self.statusBar().showMessage("Redo", 2000)

    def _on_about(self) -> None:
        QMessageBox.about(
            self,
            "About GSM State Machine Studio",
            "<b>GSM State Machine Studio</b> v1.0.0<br><br>"
            "Desktop tool for creating, editing, validating and exporting<br>"
            "GSM modem state-machine configurations for ESP32 firmware.<br><br>"
            "© ETE Engineering — Internal Engineering Tool",
        )

    # ═════════════════════════════════════════════════════════════════════
    # Public API
    # ═════════════════════════════════════════════════════════════════════

    def set_project_info(self, data: dict) -> None:
        self._nav_panel.update_project_info(data)

    def set_binary_size(self, sizes: dict) -> None:
        self._nav_panel.update_binary_size(sizes)

    def set_validation_status(self, ok: bool, message: str = "") -> None:
        if ok:
            self._sb_validation.setText("Validation: ✔ No Errors")
            self._sb_validation.setStyleSheet("color: #4caf50; padding: 0 10px;")
        else:
            self._sb_validation.setText(f"Validation: ✖ {message}")
            self._sb_validation.setStyleSheet("color: #ef5350; padding: 0 10px;")

    def set_modified(self, modified: bool) -> None:
        self._modified = modified
        title = self.windowTitle().rstrip(" *")
        self.setWindowTitle(title + (" *" if modified else ""))
        self._sb_ready.setText("Modified" if modified else "Ready")

    # ═════════════════════════════════════════════════════════════════════
    # Qt overrides
    # ═════════════════════════════════════════════════════════════════════

    def closeEvent(self, event) -> None:  # noqa: ANN001
        self._save_layout()
        log.info("MainWindow closing — layout saved.")
        super().closeEvent(event)

    # ── Private utilities ──────────────────────────────────────────────────

    def _update_title(self, project_name: str) -> None:
        self.setWindowTitle(f"{_WINDOW_TITLE} — {project_name}")
        self._sb_project.setText(f"Project: {project_name}")


# ─────────────────────────────────────────────────────────────────────────────
# Helper outside the class (used in status bar)
# ─────────────────────────────────────────────────────────────────────────────

def _vsep_status() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.Shape.VLine)
    f.setFrameShadow(QFrame.Shadow.Sunken)
    f.setFixedSize(1, 14)
    f.setStyleSheet("background-color: #3c3c3c; border: none;")
    return f
