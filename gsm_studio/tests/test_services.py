"""Unit tests for gsm_studio.app.services — file I/O, autosave versioning, binary size estimate."""

from pathlib import Path

from gsm_studio.app.models import GsmProject
from gsm_studio.app.services.project_service import (
    save_project_json,
    load_project_json,
    export_project_binary,
    import_project_binary,
    estimate_binary_size,
)
from gsm_studio.app.services.autosave_service import AutosaveService


def _sample_project() -> GsmProject:
    project = GsmProject()
    project.meta.project_name = "Service Test"
    cmd = project.commands.get_or_create("ATE0")
    resp = project.responses.get_or_create("OK")
    project.state_machine.add_state("ECHO_OFF", command_id=cmd, response_id=resp)
    return project


def test_json_file_round_trip(tmp_path: Path):
    project = _sample_project()
    path = tmp_path / "project.json"

    save_project_json(project, path)
    restored = load_project_json(path)

    assert restored.meta.project_name == "Service Test"
    assert len(restored.state_machine) == 1


def test_binary_file_round_trip(tmp_path: Path):
    project = _sample_project()
    path = tmp_path / "gsmConfig.bin"

    export_project_binary(project, path)
    restored = import_project_binary(path)

    assert len(restored.commands) == 1
    assert len(restored.state_machine) == 1


def test_estimate_binary_size_matches_actual_file_size(tmp_path: Path):
    project = _sample_project()
    path = tmp_path / "gsmConfig.bin"
    export_project_binary(project, path)

    sizes = estimate_binary_size(project)

    assert sizes["total"] == path.stat().st_size


def test_autosave_creates_incrementing_versions(tmp_path: Path):
    project = _sample_project()
    project_path = tmp_path / "MyProject.json"
    project_path.write_text("{}")

    autosave = AutosaveService(project_provider=lambda: project, project_path=project_path)

    v1 = autosave.save_snapshot()
    v2 = autosave.save_snapshot()

    assert v1.name == "v1.json"
    assert v2.name == "v2.json"
    assert (tmp_path / "History").is_dir()
