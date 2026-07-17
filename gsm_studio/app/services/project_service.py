"""
project_service.py
===================
File I/O orchestration: opening/saving JSON projects and exporting
gsmConfig.bin. Pure I/O — no undo/redo, no Qt.
"""

from __future__ import annotations

from pathlib import Path
from typing import Union

from gsm_studio.app.models.project import GsmProject
from gsm_studio.app.exporters.json_exporter import export_project_json
from gsm_studio.app.importers.json_importer import import_project_json
from gsm_studio.app.binary.serializer import serialize_project
from gsm_studio.app.binary.deserializer import deserialize_project
from gsm_studio.app.binary.constants import HEADER_SIZE, STATE_RECORD_SIZE

StrPath = Union[str, Path]


def save_project_json(project: GsmProject, path: StrPath) -> None:
    """Write `project` to `path` as a JSON project file."""
    Path(path).write_text(export_project_json(project), encoding="utf-8")


def load_project_json(path: StrPath) -> GsmProject:
    """Read a JSON project file from `path`."""
    text = Path(path).read_text(encoding="utf-8")
    return import_project_json(text)


def export_project_binary(project: GsmProject, path: StrPath) -> None:
    """Write `project` to `path` as a gsmConfig.bin binary file."""
    Path(path).write_bytes(serialize_project(project))


def import_project_binary(path: StrPath) -> GsmProject:
    """Read a gsmConfig.bin binary file from `path`."""
    data = Path(path).read_bytes()
    return deserialize_project(data)


def estimate_binary_size(project: GsmProject) -> dict[str, int]:
    """
    Live binary-size breakdown for the status bar / navigation panel.

    Returns byte counts for header, commands, responses and states plus
    the total, without writing anything to disk.
    """
    commands_size = sum(4 + len(e.value.encode("utf-8")) for e in project.commands.all())
    responses_size = sum(4 + len(e.value.encode("utf-8")) for e in project.responses.all())
    states_size = len(project.state_machine) * STATE_RECORD_SIZE

    return {
        "header": HEADER_SIZE,
        "commands": commands_size,
        "responses": responses_size,
        "states": states_size,
        "total": HEADER_SIZE + commands_size + responses_size + states_size,
    }
