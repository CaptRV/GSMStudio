"""
json_importer.py
================
Reconstructs a GsmProject from the master JSON project format — the
inverse of exporters.json_exporter.project_to_dict.
"""

from __future__ import annotations

import json

from gsm_studio.app.models.project import GsmProject, ProjectMeta
from gsm_studio.app.models.state_entry import StateEntry
from gsm_studio.app.models.library_entry import EntryLibrary
from gsm_studio.app.models.variable_entry import VariableLibrary


class JsonImportError(Exception):
    """Raised when a JSON project document is malformed."""


def _load_string_library(library: EntryLibrary, entries: list[dict], id_key: str, text_key: str) -> None:
    for entry in entries:
        library.load_entry(entry[id_key], entry[text_key], entry.get("description", ""))


def _load_variables(variables: VariableLibrary, entries: list[dict]) -> None:
    for entry in entries:
        variables.load_entry(entry["name"], entry.get("value", ""), entry.get("description", ""))


def project_from_dict(data: dict) -> GsmProject:
    """Reconstruct a GsmProject from the plain-dict JSON project structure."""
    try:
        meta_dict = data["meta"]
        libs = data["libraries"]
        sm_dict = data["state_machine"]
    except KeyError as exc:
        raise JsonImportError(f"Missing required top-level key: {exc}") from exc

    project = GsmProject(meta=ProjectMeta(**meta_dict))

    _load_string_library(project.commands, libs.get("commands", []), "id", "string")
    _load_string_library(project.responses, libs.get("responses", []), "id", "string")
    _load_string_library(project.operations, libs.get("operations", []), "index", "name")
    _load_string_library(project.response_checks, libs.get("response_checks", []), "index", "name")
    _load_variables(project.variables, libs.get("variables", []))

    for s in sm_dict.get("states", []):
        state = StateEntry(
            id=s["id"],
            name=s["name"],
            command_id=s.get("command_id"),
            response_id=s.get("response_id"),
            operation_index=s.get("operation_index"),
            response_check_index=s.get("response_check_index"),
            next_success_id=s.get("next_success_id"),
            next_failure_id=s.get("next_failure_id"),
            retry_count=s.get("retry_count", 0),
            timeout_sec=s.get("timeout_sec", 0),
            delay_ms=s.get("delay_ms", 0),
            max_response_length=s.get("max_response_length", 0),
            min_response_length=s.get("min_response_length", 0),
            restart_count=s.get("restart_count", 0),
            restart_flag=s.get("restart_flag", False),
            preemptive_flag=s.get("preemptive_flag", False),
            description=s.get("description", ""),
        )
        project.state_machine.load_state(state)

    project.state_machine.entry_state_id = sm_dict.get("entry_state_id")

    return project


def import_project_json(text: str) -> GsmProject:
    """Parse a JSON string and reconstruct a GsmProject."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise JsonImportError(f"Invalid JSON: {exc}") from exc
    return project_from_dict(data)
