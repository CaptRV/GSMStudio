"""
json_exporter.py
================
Serializes a GsmProject into the master human-readable JSON project format.
"""

from __future__ import annotations

import json
from dataclasses import asdict

from gsm_studio.app.models.project import GsmProject
from gsm_studio.app.models.library_entry import EntryLibrary
from gsm_studio.app.models.variable_entry import VariableLibrary
from gsm_studio.app.models.state_entry import StateEntry


def _string_library_to_list(library: EntryLibrary, id_key: str, text_key: str) -> list[dict]:
    return [
        {id_key: entry.id, text_key: entry.value, "description": entry.description}
        for entry in library.all()
    ]


def _variables_to_list(variables: VariableLibrary) -> list[dict]:
    return [
        {"name": v.name, "value": v.value, "description": v.description}
        for v in variables.all()
    ]


def _state_to_dict(state: StateEntry) -> dict:
    return {
        "id": state.id,
        "name": state.name,
        "command_id": state.command_id,
        "response_id": state.response_id,
        "operation_index": state.operation_index,
        "response_check_index": state.response_check_index,
        "next_success_id": state.next_success_id,
        "next_failure_id": state.next_failure_id,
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


def project_to_dict(project: GsmProject) -> dict:
    """Convert a GsmProject into the plain-dict JSON project structure."""
    return {
        "meta": asdict(project.meta),
        "libraries": {
            "commands": _string_library_to_list(project.commands, "id", "string"),
            "responses": _string_library_to_list(project.responses, "id", "string"),
            "operations": _string_library_to_list(project.operations, "index", "name"),
            "response_checks": _string_library_to_list(project.response_checks, "index", "name"),
            "variables": _variables_to_list(project.variables),
        },
        "state_machine": {
            "entry_state_id": project.state_machine.entry_state_id,
            "states": [_state_to_dict(s) for s in project.state_machine.all()],
        },
        "window_layout": {},
        "validation_results": {},
    }


def export_project_json(project: GsmProject, *, indent: int = 2) -> str:
    """Serialize a GsmProject to a JSON string (the master project file format)."""
    return json.dumps(project_to_dict(project), indent=indent, ensure_ascii=False)
