"""
GsmStudioApplication
====================
QApplication subclass responsible for:
 - Loading the global QSS dark theme.
 - Setting application-wide metadata.
 - Creating and showing the MainWindow.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase

log = logging.getLogger(__name__)

_STYLE_PATH = (
    Path(__file__).resolve().parent.parent  # gsm_studio/
    / "resources"
    / "styles"
    / "dark_theme.qss"
)


class GsmStudioApplication(QApplication):
    """
    Single QApplication instance for GSM State Machine Studio.

    Responsibilities:
     • Apply the dark-engineering QSS stylesheet.
     • Bootstrap the MainWindow.
    """

    def __init__(self, argv: list[str]) -> None:
        super().__init__(argv)

        # ── Application metadata ──────────────────────────────────────────
        self.setApplicationName("GSM State Machine Studio")
        self.setApplicationDisplayName("GSM State Machine Studio")
        self.setApplicationVersion("1.0.0")
        self.setOrganizationName("ETE Engineering")
        self.setOrganizationDomain("ete.internal")

        # ── High-DPI policy (PySide6 6.x) ────────────────────────────────
        self.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

        # ── Stylesheet ───────────────────────────────────────────────────
        self._load_stylesheet()

        # ── Main window ───────────────────────────────────────────────────
        from gsm_studio.app.views.main_window import MainWindow

        self._main_window = MainWindow()
        self._main_window.show()
        log.info("MainWindow created and shown.")

    # ──────────────────────────────────────────────────────────────────────
    # Private helpers
    # ──────────────────────────────────────────────────────────────────────

    def _load_stylesheet(self) -> None:
        """Load and apply the global QSS stylesheet."""
        if not _STYLE_PATH.exists():
            log.warning("Stylesheet not found at %s — using default style.", _STYLE_PATH)
            return
        try:
            qss = _STYLE_PATH.read_text(encoding="utf-8")
            self.setStyleSheet(qss)
            log.debug("Stylesheet loaded from %s", _STYLE_PATH)
        except OSError as exc:
            log.error("Failed to load stylesheet: %s", exc)
