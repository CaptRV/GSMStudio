"""Unit tests for gsm_studio.app.exporters/importers — JSON round trip."""

import pytest

from gsm_studio.app.models import GsmProject
from gsm_studio.app.exporters.json_exporter import export_project_json, project_to_dict
from gsm_studio.app.importers.json_importer import import_project_json, JsonImportError


def _build_sample_project() -> GsmProject:
    project = GsmProject()
    project.meta.project_name = "Test Modem Profile"

    echo_cmd = project.commands.get_or_create("ATE0")
    csq_cmd = project.commands.get_or_create("AT+CSQ")
    ok_resp = project.responses.get_or_create("OK")
    project.operations.get_or_create("CMD_SET_BEARER_PROFILE")
    project.response_checks.get_or_create("CHECK_OK")
    project.variables.get_or_create("APN", "internet", "Access point name")

    s0 = project.state_machine.add_state(
        "ECHO_OFF", command_id=echo_cmd, response_id=ok_resp,
        retry_count=5, timeout_sec=2, delay_ms=200,
        max_response_length=4, min_response_length=2,
        restart_count=30, restart_flag=True,
    )
    s1 = project.state_machine.add_state(
        "SIGNAL_QUALITY", command_id=csq_cmd, response_id=ok_resp,
        operation_index=0, response_check_index=0, preemptive_flag=True,
    )
    project.state_machine.get(s0).next_success_id = s1
    project.state_machine.get(s0).next_failure_id = s0
    project.state_machine.get(s1).next_failure_id = s0
    project.state_machine.entry_state_id = s0

    return project


def test_json_round_trip_preserves_everything():
    project = _build_sample_project()
    text = export_project_json(project)
    restored = import_project_json(text)

    assert restored.meta.project_name == "Test Modem Profile"
    assert [e.value for e in restored.commands.all()] == [e.value for e in project.commands.all()]
    assert [e.value for e in restored.operations.all()] == [e.value for e in project.operations.all()]
    assert restored.variables.get("APN").value == "internet"
    assert restored.state_machine.entry_state_id == project.state_machine.entry_state_id
    assert len(restored.state_machine) == len(project.state_machine)

    for original, got in zip(project.state_machine.all(), restored.state_machine.all()):
        assert got.id == original.id
        assert got.name == original.name
        assert got.command_id == original.command_id
        assert got.next_success_id == original.next_success_id
        assert got.next_failure_id == original.next_failure_id
        assert got.restart_flag == original.restart_flag
        assert got.preemptive_flag == original.preemptive_flag


def test_json_output_is_human_readable_and_versioned():
    project = _build_sample_project()
    data = project_to_dict(project)

    assert data["meta"]["schema_version"] == 1
    assert "libraries" in data
    assert "state_machine" in data
    assert data["state_machine"]["states"][0]["name"] == "ECHO_OFF"


def test_import_rejects_malformed_json():
    with pytest.raises(JsonImportError):
        import_project_json("{not valid json")


def test_import_rejects_missing_required_keys():
    with pytest.raises(JsonImportError):
        import_project_json("{}")
