"""Unit tests for gsm_studio.app.controllers.project_controller — dedup, undo/redo, references."""

from gsm_studio.app.controllers.project_controller import ProjectController


def test_set_state_command_deduplicates_into_library():
    ctrl = ProjectController()
    s1 = ctrl.add_state("STATE_A")
    s2 = ctrl.add_state("STATE_B")

    ctrl.set_state_command(s1, "AT+CREG?")
    ctrl.set_state_command(s2, "AT+CREG?")

    assert len(ctrl.project.commands) == 1
    assert (ctrl.project.state_machine.get(s1).command_id
            == ctrl.project.state_machine.get(s2).command_id)


def test_undo_reverts_add_state():
    ctrl = ProjectController()
    state_id = ctrl.add_state("STATE_A")
    assert len(ctrl.project.state_machine) == 1

    ctrl.undo()
    assert len(ctrl.project.state_machine) == 0
    assert ctrl.project.state_machine.get(state_id) is None

    ctrl.redo()
    assert len(ctrl.project.state_machine) == 1


def test_undo_reverts_update_state_field():
    ctrl = ProjectController()
    state_id = ctrl.add_state("STATE_A")
    ctrl.update_state(state_id, retry_count=5)
    assert ctrl.project.state_machine.get(state_id).retry_count == 5

    ctrl.undo()
    assert ctrl.project.state_machine.get(state_id).retry_count == 0

    ctrl.redo()
    assert ctrl.project.state_machine.get(state_id).retry_count == 5


def test_undo_reverts_delete_state_and_restores_fields():
    ctrl = ProjectController()
    state_id = ctrl.add_state("STATE_A")
    ctrl.update_state(state_id, timeout_sec=7)

    ctrl.delete_state(state_id)
    assert ctrl.project.state_machine.get(state_id) is None

    ctrl.undo()
    restored = ctrl.project.state_machine.get(state_id)
    assert restored is not None
    assert restored.timeout_sec == 7


def test_new_command_clears_redo_stack():
    ctrl = ProjectController()
    ctrl.add_state("A")
    ctrl.undo()
    assert ctrl.can_redo()

    ctrl.add_state("B")
    assert not ctrl.can_redo()


def test_get_previous_states_via_controller():
    ctrl = ProjectController()
    a = ctrl.add_state("A")
    b = ctrl.add_state("B")
    ctrl.update_state(a, next_success_id=b)

    assert ctrl.get_previous_states(b) == [a]


def test_get_references_for_command_library():
    ctrl = ProjectController()
    s1 = ctrl.add_state("A")
    s2 = ctrl.add_state("B")
    ctrl.set_state_command(s1, "AT+CGATT")
    ctrl.set_state_command(s2, "AT+CGATT")

    cmd_id = ctrl.project.commands.get_id("AT+CGATT")
    refs = ctrl.get_references("commands", cmd_id)

    assert sorted(refs) == sorted([s1, s2])


def test_duplicate_state_clones_fields_with_new_id():
    ctrl = ProjectController()
    s1 = ctrl.add_state("ORIGINAL")
    ctrl.set_state_command(s1, "AT+CSQ")
    ctrl.update_state(s1, retry_count=5, preemptive_flag=True)

    new_id = ctrl.duplicate_state(s1)
    clone = ctrl.project.state_machine.get(new_id)

    assert new_id != s1
    assert clone.name == "ORIGINAL_COPY"
    assert clone.command_id == ctrl.project.state_machine.get(s1).command_id
    assert clone.retry_count == 5
    assert clone.preemptive_flag is True


def test_undo_reverts_duplicate_state():
    ctrl = ProjectController()
    s1 = ctrl.add_state("ORIGINAL")
    new_id = ctrl.duplicate_state(s1)
    assert len(ctrl.project.state_machine) == 2

    ctrl.undo()
    assert len(ctrl.project.state_machine) == 1
    assert ctrl.project.state_machine.get(new_id) is None


def test_add_library_entry_creates_new_and_dedups_existing():
    ctrl = ProjectController()
    id1 = ctrl.add_library_entry("commands", "AT+CSQ")
    id2 = ctrl.add_library_entry("commands", "AT+CSQ")

    assert id1 == id2
    assert len(ctrl.project.commands) == 1


def test_undo_reverts_add_library_entry_only_if_it_was_new():
    ctrl = ProjectController()
    ctrl.add_library_entry("commands", "AT+CSQ")
    entry_id = ctrl.project.commands.get_id("AT+CSQ")

    ctrl.add_library_entry("commands", "AT+CSQ")  # dedup hit, no new undo-relevant creation
    ctrl.undo()

    assert ctrl.project.commands.get(entry_id) is not None  # first add's entry survives


def test_rename_library_entry_updates_value_keeps_id():
    ctrl = ProjectController()
    entry_id = ctrl.add_library_entry("responses", "OK")

    ctrl.rename_library_entry("responses", entry_id, "READY", "renamed")

    entry = ctrl.project.responses.get(entry_id)
    assert entry.value == "READY"
    assert entry.description == "renamed"

    ctrl.undo()
    assert ctrl.project.responses.get(entry_id).value == "OK"


def test_remove_library_entry_blocked_when_referenced():
    ctrl = ProjectController()
    s1 = ctrl.add_state("A")
    ctrl.set_state_command(s1, "AT+CSQ")
    entry_id = ctrl.project.commands.get_id("AT+CSQ")

    removed = ctrl.remove_library_entry("commands", entry_id)

    assert removed is False
    assert ctrl.project.commands.get(entry_id) is not None


def test_remove_library_entry_succeeds_when_unreferenced_and_undo_restores_it():
    ctrl = ProjectController()
    entry_id = ctrl.add_library_entry("commands", "AT+CSQ")

    removed = ctrl.remove_library_entry("commands", entry_id)

    assert removed is True
    assert ctrl.project.commands.get(entry_id) is None

    ctrl.undo()
    assert ctrl.project.commands.get(entry_id).value == "AT+CSQ"


def test_variable_add_update_remove_lifecycle():
    ctrl = ProjectController()
    ctrl.add_variable("APN", "internet", "Access point")
    assert ctrl.project.variables.get("APN").value == "internet"

    ctrl.update_variable("APN", "newinternet", "updated")
    assert ctrl.project.variables.get("APN").value == "newinternet"

    removed = ctrl.remove_variable("APN")
    assert removed is True
    assert ctrl.project.variables.get("APN") is None


def test_remove_variable_blocked_when_referenced():
    ctrl = ProjectController()
    s1 = ctrl.add_state("A")
    ctrl.set_state_command(s1, 'AT+CIPOPEN="{SERVER_IP}"')
    ctrl.add_variable("SERVER_IP", "192.168.1.1")

    removed = ctrl.remove_variable("SERVER_IP")

    assert removed is False
    assert ctrl.project.variables.get("SERVER_IP") is not None


def test_get_references_for_variables_by_text_search():
    ctrl = ProjectController()
    s1 = ctrl.add_state("A")
    ctrl.set_state_command(s1, 'AT+CIPOPEN="{SERVER_IP}"')
    ctrl.project.variables.get_or_create("SERVER_IP", "192.168.1.100")

    refs = ctrl.get_references("variables", "SERVER_IP")
    assert refs == [s1]
