"""
center_panel.py
===============
Central widget of the MainWindow.

Layout (vertical splitter)
──────────────────────────
┌─────────────────────────────────────────────────────┐
│  STATES TABLE toolbar  (title + search + buttons)   │
│  QTableView  (placeholder — full model in §1.3)     │
├─────────────────────────────────────────────────────┤
│  Library tabs  │  State-machine graph placeholder   │
│  (Commands /   │  (interactive graph — Phase 2)     │
│   Responses…)  │                                    │
└─────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QStandardItemModel, QStandardItem, QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTableView, QHeaderView, QSplitter, QTabWidget,
    QSizePolicy, QAbstractItemView, QFrame, QToolButton, QSpacerItem,
)

from gsm_studio.app.views.state_table_model import (
    STATE_TABLE_COLUMNS,
    TARGET_STATE_ID_ROLE,
    COL_PREV_STATES,
    COL_NEXT_SUCCESS,
    COL_NEXT_FAILURE,
)

log = logging.getLogger(__name__)

# ── Library-tab column definitions ──────────────────────────────────────────
_LIB_COLS: dict[str, list[str]] = {
    "COMMANDS":      ["ID", "AT Command",       "Description", "Used In States"],
    "RESPONSES":     ["ID", "Response String",  "Description", "Used In States"],
    "RESPONSE CKS":  ["Index", "Name",          "Description", "Used In States"],
    "VARIABLES":     ["Name", "Value",          "Description", "Used In States"],
}


# ─────────────────────────────────────────────────────────────────────────────
# Small helpers
# ─────────────────────────────────────────────────────────────────────────────

def _btn(label: str, css_class: str = "", tooltip: str = "",
         checkable: bool = False) -> QPushButton:
    b = QPushButton(label)
    if css_class:
        b.setProperty("class", css_class)
    if tooltip:
        b.setToolTip(tooltip)
    if checkable:
        b.setCheckable(True)
    b.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return b


def _vsep() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.Shape.VLine)
    f.setFrameShadow(QFrame.Shadow.Sunken)
    f.setFixedWidth(1)
    f.setStyleSheet("background-color: #3c3c3c; border: none;")
    return f


# ─────────────────────────────────────────────────────────────────────────────
# CenterPanel
# ─────────────────────────────────────────────────────────────────────────────

class CenterPanel(QWidget):
    """
    Central panel: state table (top) + library tabs / graph (bottom).

    Signals
    -------
    add_state_clicked       — toolbar Add State button pressed
    delete_state_clicked    — toolbar Delete button pressed
    duplicate_state_clicked — toolbar Duplicate button pressed
    search_text_changed     — search bar text changed
    state_ref_clicked       — user clicked a Prev/Next-Success/Next-Failure cell
    """

    add_state_clicked       = Signal()
    delete_state_clicked    = Signal()
    duplicate_state_clicked = Signal()
    move_up_clicked         = Signal()
    move_down_clicked       = Signal()
    search_text_changed     = Signal(str)
    state_ref_clicked       = Signal(int)
    library_add_clicked     = Signal(str)   # tab_name
    library_edit_clicked    = Signal(str)   # tab_name
    library_delete_clicked  = Signal(str)   # tab_name

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("CenterPanel")
        self._state_count = 0
        self._build_ui()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        vsplit = QSplitter(Qt.Orientation.Vertical)
        vsplit.setChildrenCollapsible(False)

        vsplit.addWidget(self._build_table_area())
        vsplit.addWidget(self._build_bottom_area())
        vsplit.setSizes([560, 260])

        root.addWidget(vsplit)

    # ── States Table area ──────────────────────────────────────────────────

    def _build_table_area(self) -> QWidget:
        w = QWidget()
        w.setObjectName("tableArea")
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_table_toolbar())
        layout.addWidget(self._build_states_table())
        return w

    def _build_table_toolbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("tableToolbar")
        bar.setFixedHeight(42)
        h = QHBoxLayout(bar)
        h.setContentsMargins(8, 4, 8, 4)
        h.setSpacing(6)

        # Title
        self._table_title = QLabel("STATES TABLE  (0)")
        self._table_title.setStyleSheet(
            "color: #888888; font-size: 12px; font-weight: bold; "
            "letter-spacing: 0.5px;")
        h.addWidget(self._table_title)

        h.addSpacerItem(QSpacerItem(
            12, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum))

        # Search
        self._search_box = QLineEdit()
        self._search_box.setPlaceholderText("Search states…")
        self._search_box.setFixedWidth(180)
        self._search_box.textChanged.connect(self.search_text_changed)
        h.addWidget(self._search_box)

        # Filter icon button
        flt = QToolButton()
        flt.setText("⊟")
        flt.setToolTip("Filter states")
        flt.setFixedSize(28, 28)
        h.addWidget(flt)

        h.addWidget(_vsep())

        # Action buttons
        self._btn_add  = _btn("＋  Add State", "primary",  "Add a new state",       )
        self._btn_del  = _btn("✖  Delete",     "danger",   "Delete selected state"  )
        self._btn_dup  = _btn("⧉  Duplicate",  "",         "Duplicate selected state")
        self._btn_up   = _btn("↑  Move Up",    "",         "Move state up"          )
        self._btn_down = _btn("↓  Move Down",  "",         "Move state down"        )
        self._btn_links= _btn("⛓  Show Links", "",         "Highlight incoming/outgoing links",
                              checkable=True)

        for b in (self._btn_add, self._btn_del, self._btn_dup,
                  self._btn_up, self._btn_down, self._btn_links):
            h.addWidget(b)

        h.addStretch(1)

        # Wire signals
        self._btn_add .clicked.connect(self.add_state_clicked)
        self._btn_del .clicked.connect(self.delete_state_clicked)
        self._btn_dup .clicked.connect(self.duplicate_state_clicked)
        self._btn_up  .clicked.connect(self.move_up_clicked)
        self._btn_down.clicked.connect(self.move_down_clicked)

        return bar

    def _build_states_table(self) -> QTableView:
        self._table = QTableView()
        self._table.setObjectName("statesTable")
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked |
                                    QAbstractItemView.EditTrigger.EditKeyPressed)
        self._table.setShowGrid(True)
        self._table.setWordWrap(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(26)
        self._table.setSortingEnabled(False)
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.clicked.connect(self._on_table_cell_clicked)

        # Column widths (model is assigned externally by MainWindow, which
        # owns the ProjectController the real StateTableModel is backed by)
        hdr = self._table.horizontalHeader()
        hdr.setHighlightSections(False)
        hdr.setStretchLastSection(True)
        hdr.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft |
                                 Qt.AlignmentFlag.AlignVCenter)
        for col_idx, (_, width) in enumerate(STATE_TABLE_COLUMNS):
            self._table.setColumnWidth(col_idx, width)

        return self._table

    def _on_table_cell_clicked(self, index) -> None:  # noqa: ANN001
        if index.column() not in (COL_PREV_STATES, COL_NEXT_SUCCESS, COL_NEXT_FAILURE):
            return
        target = index.data(TARGET_STATE_ID_ROLE)
        if isinstance(target, list):
            if len(target) == 1:
                self.state_ref_clicked.emit(target[0])
        elif isinstance(target, int):
            self.state_ref_clicked.emit(target)

    # ── Bottom area ────────────────────────────────────────────────────────

    def _build_bottom_area(self) -> QSplitter:
        hsplit = QSplitter(Qt.Orientation.Horizontal)
        hsplit.setChildrenCollapsible(False)

        hsplit.addWidget(self._build_library_tabs())
        hsplit.addWidget(self._build_graph_placeholder())
        hsplit.setSizes([420, 560])
        return hsplit

    def _build_library_tabs(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._lib_tabs = QTabWidget()
        self._lib_tabs.setDocumentMode(True)

        self._lib_table_views: dict[str, QTableView] = {}
        self._lib_footer_buttons: dict[str, dict[str, QPushButton]] = {}

        for tab_name, columns in _LIB_COLS.items():
            tab_w = QWidget()
            tab_layout = QVBoxLayout(tab_w)
            tab_layout.setContentsMargins(0, 0, 0, 0)
            tab_layout.setSpacing(0)

            tv = self._make_library_table(columns)
            self._lib_table_views[tab_name] = tv
            tab_layout.addWidget(tv)
            tab_layout.addWidget(self._build_lib_footer(tab_name))

            self._lib_tabs.addTab(tab_w, f"{tab_name}  (0)")

        layout.addWidget(self._lib_tabs)
        return container

    def _make_library_table(self, columns: list[str]) -> QTableView:
        tv = QTableView()
        tv.setAlternatingRowColors(True)
        tv.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tv.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tv.verticalHeader().setVisible(False)
        tv.verticalHeader().setDefaultSectionSize(22)
        tv.setShowGrid(True)
        tv.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        mdl = QStandardItemModel(0, len(columns))
        for ci, col in enumerate(columns):
            mdl.setHorizontalHeaderItem(ci, QStandardItem(col))
        tv.setModel(mdl)

        tv.horizontalHeader().setStretchLastSection(True)
        tv.horizontalHeader().setHighlightSections(False)
        return tv

    def _build_lib_footer(self, tab_name: str) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(32)
        bar.setStyleSheet("background-color: #1f1f1f; border-top: 1px solid #333333;")
        h = QHBoxLayout(bar)
        h.setContentsMargins(6, 2, 6, 2)
        h.setSpacing(4)

        btn_add = _btn("＋ Add", "")
        btn_edit = _btn("✎ Edit", "")
        btn_del = _btn("✖ Delete", "danger")
        for b in (btn_add, btn_edit, btn_del):
            h.addWidget(b)

        btn_add.clicked.connect(lambda: self.library_add_clicked.emit(tab_name))
        btn_edit.clicked.connect(lambda: self.library_edit_clicked.emit(tab_name))
        btn_del.clicked.connect(lambda: self.library_delete_clicked.emit(tab_name))
        self._lib_footer_buttons[tab_name] = {"add": btn_add, "edit": btn_edit, "delete": btn_del}

        h.addWidget(_vsep())

        h.addWidget(_btn("⬆ Import CSV", "", "Import library entries from CSV"))
        h.addWidget(_btn("⬇ Export CSV", "", "Export library entries to CSV"))
        h.addStretch(1)
        return bar

    def _build_graph_placeholder(self) -> QWidget:
        w = QWidget()
        w.setObjectName("graphPlaceholder")
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Mini toolbar (matches screenshot zoom/export icons)
        toolbar = QWidget()
        toolbar.setFixedHeight(32)
        toolbar.setStyleSheet(
            "background-color: #1f1f1f; border-bottom: 1px solid #333333;")
        th = QHBoxLayout(toolbar)
        th.setContentsMargins(6, 2, 6, 2)
        th.setSpacing(4)
        title = QLabel("STATE MACHINE GRAPH")
        title.setStyleSheet(
            "color: #666666; font-size: 11px; font-weight: bold; "
            "letter-spacing: 0.5px;")
        th.addWidget(title)
        th.addStretch(1)

        for icon, tip in [("🔍+", "Zoom in"), ("🔍−", "Zoom out"),
                          ("⊡", "Fit"), ("↺", "Reset"),
                          ("⇪", "Export PNG")]:
            b = QToolButton()
            b.setText(icon)
            b.setToolTip(tip)
            b.setFixedSize(26, 26)
            b.setStyleSheet("background: transparent; border: none; color: #666;")
            th.addWidget(b)

        layout.addWidget(toolbar)

        # Placeholder body
        body = QLabel(
            "Interactive State Machine Graph\n\n"
            "Phase 2 — Cytoscape.js / D3.js\n\n"
            "Will support:\n"
            "  Zoom · Pan · Search\n"
            "  Highlight path\n"
            "  Export PNG / SVG / HTML"
        )
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.setStyleSheet(
            "color: #2e2e2e; font-size: 13px; "
            "background-color: #1a1a1a;")
        layout.addWidget(body, 1)
        return w

    # ── Public API ─────────────────────────────────────────────────────────

    def set_state_count(self, count: int) -> None:
        """Update the states-table title counter (model reset is the model's own job)."""
        self._state_count = count
        self._table_title.setText(f"STATES TABLE  ({count})")

    def update_lib_tab_count(self, tab_name: str, count: int) -> None:
        """Update the tab label count, e.g. 'COMMANDS  (63)'."""
        for i in range(self._lib_tabs.count()):
            lbl = self._lib_tabs.tabText(i)
            if lbl.startswith(tab_name):
                self._lib_tabs.setTabText(i, f"{tab_name}  ({count})")
                break

    def library_footer_button(self, tab_name: str, action: str) -> Optional[QPushButton]:
        """Return the real Add/Edit/Delete QPushButton for a library tab (for testing/automation)."""
        return self._lib_footer_buttons.get(tab_name, {}).get(action)

    def selected_library_row(self, tab_name: str) -> Optional[int]:
        """Return the currently selected row index for a library tab, or None."""
        tv = self._lib_table_views.get(tab_name)
        if tv is None or tv.selectionModel() is None or not tv.selectionModel().hasSelection():
            return None
        return tv.currentIndex().row()

    def library_row_key(self, tab_name: str, row: int) -> Optional[str]:
        """Return column-0 text (entry ID or variable name) for a given library-tab row."""
        tv = self._lib_table_views.get(tab_name)
        if tv is None:
            return None
        item = tv.model().item(row, 0)
        return item.text() if item else None

    def set_library_rows(self, tab_name: str, rows: list[list[str]]) -> None:
        """Replace a library tab's table contents with `rows` and update its count."""
        tv = self._lib_table_views.get(tab_name)
        if tv is None:
            return
        model = tv.model()
        model.setRowCount(0)
        for row_values in rows:
            items = [QStandardItem(v) for v in row_values]
            for item in items:
                item.setEditable(False)
            model.appendRow(items)
        self.update_lib_tab_count(tab_name, len(rows))

    @property
    def table_view(self) -> QTableView:
        """Expose the states QTableView for external model assignment."""
        return self._table
