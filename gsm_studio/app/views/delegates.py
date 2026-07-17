"""
delegates.py
============
EditableComboDelegate — a single reusable QStyledItemDelegate used for
every "pick from a known list, or type a new one" column in the state
table (Command, Response, Operation, Response Check, Next Success,
Next Failure). The delegate itself has no knowledge of what the choices
mean; it just reads them from CHOICES_ROLE on the model, matching the
spec's "reusable dropdown with add-new" requirement for every one of
those fields.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QStyledItemDelegate

from gsm_studio.app.views.state_table_model import CHOICES_ROLE


class EditableComboDelegate(QStyledItemDelegate):
    """Renders an editable QComboBox populated from the model's CHOICES_ROLE."""

    def createEditor(self, parent, option, index):  # noqa: ANN001
        combo = QComboBox(parent)
        combo.setEditable(True)
        combo.addItems(index.data(CHOICES_ROLE) or [])
        return combo

    def setEditorData(self, editor: QComboBox, index) -> None:  # noqa: ANN001
        current = index.data(Qt.ItemDataRole.EditRole) or ""
        pos = editor.findText(current)
        if pos >= 0:
            editor.setCurrentIndex(pos)
        else:
            editor.setEditText(current)

    def setModelData(self, editor: QComboBox, model, index) -> None:  # noqa: ANN001
        model.setData(index, editor.currentText(), Qt.ItemDataRole.EditRole)
