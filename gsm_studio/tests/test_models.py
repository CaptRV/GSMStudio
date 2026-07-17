"""Unit tests for gsm_studio.app.models — dedup, previous-state, instantiation."""

from gsm_studio.app.models import EntryLibrary, VariableLibrary, StateMachine, GsmProject


def test_entry_library_deduplicates_by_value():
    lib = EntryLibrary()
    id1 = lib.get_or_create("AT+CSQ")
    id2 = lib.get_or_create("AT+CSQ")
    id3 = lib.get_or_create("ATE0")

    assert id1 == id2
    assert id3 != id1
    assert len(lib) == 2
    assert lib.get(id1).value == "AT+CSQ"


def test_entry_library_ids_are_never_reused():
    lib = EntryLibrary()
    id1 = lib.get_or_create("AT")
    lib.remove(id1)
    id2 = lib.get_or_create("AT")
    assert id2 != id1


def test_variable_library_dedup_by_name():
    lib = VariableLibrary()
    lib.get_or_create("APN", "internet")
    lib.get_or_create("APN", "should-not-overwrite")

    assert lib.get("APN").value == "internet"
    assert len(lib) == 1


def test_state_machine_previous_states_computed():
    sm = StateMachine()
    a = sm.add_state("POWER_ON")
    b = sm.add_state("ECHO_OFF")
    c = sm.add_state("NETWORK")

    sm.get(a).next_success_id = b
    sm.get(a).next_failure_id = a
    sm.get(b).next_success_id = c
    sm.get(b).next_failure_id = a

    assert sm.get_previous_states(b) == [a]
    assert sorted(sm.get_previous_states(a)) == [a, b]
    assert sm.get_previous_states(c) == [b]
    assert sm.get_previous_states(999) == []


def test_state_machine_ids_are_permanent_across_removal():
    sm = StateMachine()
    a = sm.add_state("A")
    sm.add_state("B")
    sm.remove_state(a)
    c = sm.add_state("C")

    assert c != a
    assert sm.get(a) is None


def test_gsm_project_instantiation_and_find_references():
    project = GsmProject()
    cmd_id = project.commands.get_or_create("AT+CGATT")

    s1 = project.state_machine.add_state("NETWORK_ATTACH")
    s2 = project.state_machine.add_state("NETWORK_CHECK")
    project.state_machine.get(s1).command_id = cmd_id
    project.state_machine.get(s2).command_id = cmd_id

    refs = project.find_state_references("command_id", cmd_id)

    assert sorted(refs) == sorted([s1, s2])
    assert project.meta.project_name == "Untitled Project"
