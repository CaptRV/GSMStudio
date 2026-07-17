"""
autosave_service.py
====================
Timer-driven autosave: periodically writes a versioned JSON snapshot of
the current project into a `History/` folder next to the project file.

This class does not own a timer itself — the UI layer (Section 1.6) is
responsible for calling `save_snapshot()` on a schedule (e.g. via
QTimer), keeping this service free of any Qt dependency so it stays
trivially unit-testable.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional, Union

from gsm_studio.app.models.project import GsmProject
from gsm_studio.app.exporters.json_exporter import export_project_json

StrPath = Union[str, Path]


class AutosaveService:
    """Writes numbered version snapshots (v1, v2, v3, ...) to a History folder."""

    def __init__(
        self,
        project_provider: Callable[[], GsmProject],
        project_path: Optional[StrPath] = None,
    ) -> None:
        self._project_provider = project_provider
        self.project_path: Optional[Path] = Path(project_path) if project_path else None

    def set_project_path(self, project_path: StrPath) -> None:
        self.project_path = Path(project_path)

    def save_snapshot(self) -> Path:
        """Write a new versioned snapshot and return its path."""
        snapshot_path = self._next_version_path()
        snapshot_path.write_text(
            export_project_json(self._project_provider()), encoding="utf-8"
        )
        return snapshot_path

    def _history_dir(self) -> Path:
        if self.project_path is None:
            raise ValueError("Cannot autosave: no project path has been set yet")
        history_dir = self.project_path.parent / "History"
        history_dir.mkdir(parents=True, exist_ok=True)
        return history_dir

    def _next_version_path(self) -> Path:
        history_dir = self._history_dir()
        existing = [
            int(p.stem[1:]) for p in history_dir.glob("v*.json") if p.stem[1:].isdigit()
        ]
        next_version = max(existing, default=0) + 1
        return history_dir / f"v{next_version}.json"
