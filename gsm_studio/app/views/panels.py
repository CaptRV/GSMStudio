"""
panels.py
=========
Reusable dock-panel widgets that compose the MainWindow.

 ┌──────────────────────────────────────────────────────────────┐
 │  NavigationDock   — left dock: nav list + project info       │
 │  InspectorDock    — right dock: state details + tree view    │
 └──────────────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QFrame, QScrollArea, QSizePolicy,
    QGridLayout, QTreeWidget, QTreeWidgetItem, QSplitter,
    QSpacerItem,
)
from PySide6.QtGui import QFont, QColor

log = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Helper: section title strip
# ─────────────────────────────────────────────────────────────────────────────

def _make_section_title(text: str) -> QLabel:
    """Return a styled uppercase section title label."""
    lbl = QLabel(text.upper())
    lbl.setObjectName("sectionTitle")
    lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return lbl


def _make_hsep() -> QFrame:
    """Return a 1-px horizontal separator line."""
    sep = QFrame()
    sep.setFrameShape(QFrame.Shape.HLine)
    sep.setFrameShadow(QFrame.Shadow.Sunken)
    sep.setFixedHeight(1)
    sep.setStyleSheet("background-color: #333333; border: none;")
    return sep


# ─────────────────────────────────────────────────────────────────────────────
# Navigation Dock content widget
# ─────────────────────────────────────────────────────────────────────────────

# Maps nav-item label → (icon-text, tooltip)
_NAV_ITEMS: list[tuple[str, str, str]] = [
    ("States",          "⊞",  "View and edit all states"),
    ("Commands",        "⌨",  "AT Command library"),
    ("Responses",       "↩",  "Response string library"),
    ("Operations",      "⚙",  "Firmware operation index library"),
    ("Response Checks", "✔",  "Response-check function library"),
    ("Variables",       "{}",  "Variable / placeholder library"),
    ("Project Settings","⚒",  "Global project configuration"),
    ("Validation",      "⚠",  "Run validation checks"),
    ("Simulator",       "▶",  "State machine simulator"),
]


class NavigationPanel(QWidget):
    """
    Left-dock content widget.

    Sections
    ────────
    1. Navigation list
    2. Project Information summary
    3. Binary Size Estimate
    """

    #: Emitted when the user clicks a navigation item.
    #: Payload is the item label string, e.g. "States".
    nav_item_selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("NavigationPanel")
        self._build_ui()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 1 ── Navigation list
        root.addWidget(_make_section_title("Navigation"))
        self._nav_list = self._build_nav_list()
        root.addWidget(self._nav_list)

        # 2 ── Project Information
        root.addWidget(_make_hsep())
        root.addWidget(_make_section_title("Project Information"))
        root.addWidget(self._build_project_info())

        # 3 ── Binary Size Estimate
        root.addWidget(_make_hsep())
        root.addWidget(_make_section_title("Binary Size Estimate"))
        root.addWidget(self._build_binary_size())

        # Push everything to the top
        root.addStretch(1)

    def _build_nav_list(self) -> QListWidget:
        lw = QListWidget()
        lw.setObjectName("navList")
        lw.setSpacing(0)
        lw.setIconSize(lw.iconSize())
        lw.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        for label, icon_text, tooltip in _NAV_ITEMS:
            item = QListWidgetItem(f"  {icon_text}  {label}")
            item.setData(Qt.ItemDataRole.UserRole, label)
            item.setToolTip(tooltip)
            lw.addItem(item)

        # Select "States" by default
        lw.setCurrentRow(0)
        lw.setFixedHeight(len(_NAV_ITEMS) * 36)
        lw.currentItemChanged.connect(self._on_nav_changed)
        return lw

    def _build_project_info(self) -> QWidget:
        container = QWidget()
        container.setObjectName("projectInfoContainer")
        layout = QGridLayout(container)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setHorizontalSpacing(8)
        layout.setVerticalSpacing(4)
        layout.setColumnStretch(1, 1)

        rows = [
            ("Project Name", "Untitled Project"),
            ("Description",  "—"),
            ("Version",      "1.0.0"),
            ("Entry State",  "—"),
            ("Total States", "0"),
            ("Total Commands","0"),
            ("Total Responses","0"),
            ("Last Modified", "—"),
        ]

        self._project_info_values: dict[str, QLabel] = {}
        for row_idx, (lbl_text, val_text) in enumerate(rows):
            lbl = QLabel(lbl_text + ":")
            lbl.setObjectName("projectInfoLabel")
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)

            val = QLabel(val_text)
            val.setObjectName("projectInfoValue")
            val.setWordWrap(True)
            val.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

            layout.addWidget(lbl, row_idx, 0)
            layout.addWidget(val, row_idx, 1)
            self._project_info_values[lbl_text] = val

        return container

    def _build_binary_size(self) -> QWidget:
        container = QWidget()
        layout = QGridLayout(container)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setHorizontalSpacing(8)
        layout.setVerticalSpacing(3)
        layout.setColumnStretch(1, 1)

        rows = [
            ("Header",    "32 bytes"),
            ("Commands",  "0 bytes"),
            ("Responses", "0 bytes"),
            ("States",    "0 bytes"),
            ("Total",     "32 bytes"),
        ]

        self._size_labels: dict[str, QLabel] = {}
        for row_idx, (key, val_text) in enumerate(rows):
            lbl = QLabel(key + ":")
            lbl.setObjectName("projectInfoLabel")
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight)

            val = QLabel(val_text)
            val.setObjectName("binarySizeValue")
            # Make "Total" row bold
            if key == "Total":
                font = val.font()
                font.setBold(True)
                val.setFont(font)

            layout.addWidget(lbl, row_idx, 0)
            layout.addWidget(val, row_idx, 1)
            self._size_labels[key] = val

        return container

    # ── Slots ──────────────────────────────────────────────────────────────

    def _on_nav_changed(self, current: QListWidgetItem,
                         previous: QListWidgetItem) -> None:
        if current:
            label = current.data(Qt.ItemDataRole.UserRole)
            self.nav_item_selected.emit(label)

    # ── Public API ─────────────────────────────────────────────────────────

    def update_project_info(self, data: dict[str, str]) -> None:
        """Update displayed project-information fields."""
        for key, value in data.items():
            if key in self._project_info_values:
                self._project_info_values[key].setText(str(value))

    def update_binary_size(self, sizes: dict[str, str]) -> None:
        """Update displayed binary-size fields."""
        for key, value in sizes.items():
            if key in self._size_labels:
                self._size_labels[key].setText(str(value))

    def select_nav_item(self, label: str) -> None:
        """Programmatically select a nav item by label."""
        for i in range(self._nav_list.count()):
            item = self._nav_list.item(i)
            if item and item.data(Qt.ItemDataRole.UserRole) == label:
                self._nav_list.setCurrentItem(item)
                break


# ─────────────────────────────────────────────────────────────────────────────
# Inspector / Right Dock
# ─────────────────────────────────────────────────────────────────────────────

class ClickableLabel(QLabel):
    """A QLabel that emits clicked(state_id) when clicked — used for state hyperlinks."""

    clicked = Signal(int)

    def __init__(self, text: str = "", state_id: int = -1,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self._state_id = state_id
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_state(self, text: str, state_id: int) -> None:
        self.setText(text)
        self._state_id = state_id
        self.setVisible(state_id >= 0)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001
        if self._state_id >= 0:
            self.clicked.emit(self._state_id)
        super().mousePressEvent(event)


class InspectorPanel(QWidget):
    """
    Right-dock content widget.

    Sections (top → bottom)
    ────────────────────────
    1. STATE DETAILS  — id, name, command, response, op-idx, resp-check-idx
    2. LINKS          — previous (incoming), next-success, next-failure
    3. PARAMETERS     — retry, timeout, delay, lengths, restart, flags
    4. TREE VIEW      — live collapsible state tree
    """

    #: Emitted when any state hyperlink is clicked.
    state_link_clicked = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._build_ui()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)

        # Top scroll area: details + links + params
        splitter.addWidget(self._build_details_scroll())
        # Bottom: tree view
        splitter.addWidget(self._build_tree_view())

        splitter.setSizes([580, 300])
        root.addWidget(splitter)

    def _build_details_scroll(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setObjectName("inspectorContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(_make_section_title("State Details"))
        layout.addWidget(self._build_state_details())

        layout.addWidget(_make_hsep())
        layout.addWidget(_make_section_title("Links"))
        layout.addWidget(self._build_links_section())

        layout.addWidget(_make_hsep())
        layout.addWidget(_make_section_title("Parameters"))
        layout.addWidget(self._build_params_section())

        layout.addStretch(1)
        scroll.setWidget(content)
        return scroll

    def _build_state_details(self) -> QWidget:
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(10, 6, 10, 6)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnStretch(1, 1)

        fields = [
            ("State ID",             "—"),
            ("State Name",           "—"),
            ("AT Command",           "—"),
            ("Expected Response",    "—"),
            ("Operation Index",      "—"),
            ("Response Check Index", "—"),
        ]

        self._detail_labels: dict[str, QLabel] = {}
        for row, (key, default) in enumerate(fields):
            lbl = QLabel(key + ":")
            lbl.setObjectName("projectInfoLabel")
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)

            val = QLabel(default)
            val.setObjectName("projectInfoValue")
            val.setWordWrap(True)

            grid.addWidget(lbl, row, 0)
            grid.addWidget(val, row, 1)
            self._detail_labels[key] = val

        return w

    def _build_links_section(self) -> QWidget:
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(10, 6, 10, 6)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnStretch(1, 1)

        # Previous states (multiple incoming links possible)
        lbl_prev = QLabel("Prev States:")
        lbl_prev.setObjectName("projectInfoLabel")
        lbl_prev.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        self._prev_states_container = QVBoxLayout()
        prev_w = QWidget()
        prev_w.setLayout(self._prev_states_container)

        # Next success
        lbl_suc = QLabel("Next Success:")
        lbl_suc.setObjectName("projectInfoLabel")
        lbl_suc.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._link_success = ClickableLabel("—", -1)
        self._link_success.setProperty("class", "success-link")
        self._link_success.clicked.connect(self.state_link_clicked)

        # Next failure
        lbl_fail = QLabel("Next Failure:")
        lbl_fail.setObjectName("projectInfoLabel")
        lbl_fail.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._link_failure = ClickableLabel("—", -1)
        self._link_failure.setProperty("class", "failure-link")
        self._link_failure.clicked.connect(self.state_link_clicked)

        grid.addWidget(lbl_prev, 0, 0)
        grid.addWidget(prev_w,   0, 1)
        grid.addWidget(lbl_suc,  1, 0)
        grid.addWidget(self._link_success,  1, 1)
        grid.addWidget(lbl_fail, 2, 0)
        grid.addWidget(self._link_failure,  2, 1)
        return w

    def _build_params_section(self) -> QWidget:
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(10, 6, 10, 6)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnStretch(1, 1)

        params = [
            ("Retry Count",              "—"),
            ("Timeout (Seconds)",        "—"),
            ("Delay Between Cmds (ms)",  "—"),
            ("Max Response Length",      "—"),
            ("Min Response Length",      "—"),
            ("Restart After Fail Count", "—"),
            ("Restart Module on Fail",   "—"),
            ("Preemptive Command",       "—"),
            ("Description",             "—"),
        ]

        self._param_labels: dict[str, QLabel] = {}
        for row, (key, default) in enumerate(params):
            lbl = QLabel(key + ":")
            lbl.setObjectName("projectInfoLabel")
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)

            val = QLabel(default)
            val.setObjectName("projectInfoValue")
            val.setWordWrap(True)

            grid.addWidget(lbl, row, 0)
            grid.addWidget(val, row, 1)
            self._param_labels[key] = val

        return w

    def _build_tree_view(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(_make_section_title("Tree View"))

        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setRootIsDecorated(True)
        self._tree.setAnimated(True)
        self._tree.setIndentation(14)

        # Placeholder root item
        root_item = QTreeWidgetItem(["▶  START"])
        root_item.setForeground(0, QColor("#4fc3f7"))
        self._tree.addTopLevelItem(root_item)
        root_item.setExpanded(True)

        placeholder = QTreeWidgetItem(root_item, ["  (no states yet)"])
        placeholder.setForeground(0, QColor("#555555"))

        layout.addWidget(self._tree)
        return w

    # ── Public API ─────────────────────────────────────────────────────────

    def clear_state(self) -> None:
        """Reset inspector to blank/placeholder values."""
        for lbl in self._detail_labels.values():
            lbl.setText("—")
        for lbl in self._param_labels.values():
            lbl.setText("—")
        self._link_success.set_state("—", -1)
        self._link_failure.set_state("—", -1)
        # clear previous links
        while self._prev_states_container.count():
            item = self._prev_states_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def update_from_state(self, state_data: dict) -> None:
        """
        Populate inspector from a dictionary describing the selected state.

        Expected keys (all optional):
            state_id, name, command, response, operation_index,
            response_check_index, retry_count, timeout_sec, delay_ms,
            max_response_length, min_response_length, restart_count,
            restart_flag, preemptive_flag, description,
            prev_states: list[dict(id, name)],
            next_success: dict(id, name) | None,
            next_failure: dict(id, name) | None,
        """
        def _v(val, default: str = "—") -> str:
            return str(val) if val not in (None, "") else default

        # State details
        self._detail_labels["State ID"].setText(_v(state_data.get("state_id")))
        self._detail_labels["State Name"].setText(_v(state_data.get("name")))
        self._detail_labels["AT Command"].setText(_v(state_data.get("command")))
        self._detail_labels["Expected Response"].setText(_v(state_data.get("response")))
        self._detail_labels["Operation Index"].setText(_v(state_data.get("operation_index")))
        self._detail_labels["Response Check Index"].setText(
            _v(state_data.get("response_check_index")))

        # Links — clear first
        while self._prev_states_container.count():
            item = self._prev_states_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        prev = state_data.get("prev_states", [])
        if prev:
            for ps in prev:
                lbl = ClickableLabel(
                    f"{ps['id']} - {ps['name']}", ps["id"])
                lbl.setProperty("class", "state-link")
                lbl.clicked.connect(self.state_link_clicked)
                self._prev_states_container.addWidget(lbl)
        else:
            placeholder = QLabel("—")
            placeholder.setObjectName("projectInfoValue")
            self._prev_states_container.addWidget(placeholder)

        ns = state_data.get("next_success")
        if ns:
            self._link_success.set_state(f"{ns['id']} - {ns['name']}", ns["id"])
        else:
            self._link_success.set_state("—", -1)

        nf = state_data.get("next_failure")
        if nf:
            self._link_failure.set_state(f"{nf['id']} - {nf['name']}", nf["id"])
        else:
            self._link_failure.set_state("—", -1)

        # Parameters
        self._param_labels["Retry Count"].setText(_v(state_data.get("retry_count")))
        self._param_labels["Timeout (Seconds)"].setText(_v(state_data.get("timeout_sec")))
        self._param_labels["Delay Between Cmds (ms)"].setText(_v(state_data.get("delay_ms")))
        self._param_labels["Max Response Length"].setText(
            _v(state_data.get("max_response_length")))
        self._param_labels["Min Response Length"].setText(
            _v(state_data.get("min_response_length")))
        self._param_labels["Restart After Fail Count"].setText(
            _v(state_data.get("restart_count")))
        self._param_labels["Restart Module on Fail"].setText(
            "✔" if state_data.get("restart_flag") else "✘")
        self._param_labels["Preemptive Command"].setText(
            "✔" if state_data.get("preemptive_flag") else "✘")
        self._param_labels["Description"].setText(_v(state_data.get("description")))

    def rebuild_tree(self, states: list[dict]) -> None:
        """
        Rebuild the tree view from a flat list of state dicts.

        Each dict: { id, name, next_success_id, next_failure_id }
        """
        self._tree.clear()
        if not states:
            root_item = QTreeWidgetItem(["▶  START"])
            root_item.setForeground(0, QColor("#4fc3f7"))
            self._tree.addTopLevelItem(root_item)
            QTreeWidgetItem(root_item, ["  (no states yet)"])
            root_item.setExpanded(True)
            return

        root_item = QTreeWidgetItem(["▶  START"])
        root_item.setForeground(0, QColor("#4fc3f7"))
        self._tree.addTopLevelItem(root_item)
        root_item.setExpanded(True)

        for s in states:
            node = QTreeWidgetItem(root_item, [f"  {s['id']} — {s['name']}"])
            node.setForeground(0, QColor("#c0c0c0"))
            node.setData(0, Qt.ItemDataRole.UserRole, s["id"])
