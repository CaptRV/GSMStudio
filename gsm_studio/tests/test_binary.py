"""Unit tests for gsm_studio.app.binary — round trip, CRC and magic validation."""

import struct

import pytest

from gsm_studio.app.models import GsmProject
from gsm_studio.app.binary.constants import HEADER_FORMAT, MAGIC_NUMBER
from gsm_studio.app.binary.serializer import serialize_project, BinarySerializationError
from gsm_studio.app.binary.deserializer import deserialize_project, BinaryDeserializationError


def _build_sample_project() -> GsmProject:
    project = GsmProject()
    echo_cmd = project.commands.get_or_create("ATE0")
    csq_cmd = project.commands.get_or_create("AT+CSQ")
    ok_resp = project.responses.get_or_create("OK")

    s0 = project.state_machine.add_state(
        "ECHO_OFF",
        command_id=echo_cmd,
        response_id=ok_resp,
        retry_count=5,
        timeout_sec=2,
        delay_ms=200,
        max_response_length=4,
        min_response_length=2,
        restart_count=30,
        restart_flag=True,
        preemptive_flag=False,
    )
    s1 = project.state_machine.add_state(
        "SIGNAL_QUALITY",
        command_id=csq_cmd,
        response_id=ok_resp,
        operation_index=5,
        response_check_index=0,
        preemptive_flag=True,
    )
    project.state_machine.get(s0).next_success_id = s1
    project.state_machine.get(s0).next_failure_id = s0
    project.state_machine.get(s1).next_failure_id = s0

    return project


def test_round_trip_preserves_libraries_and_state_fields():
    project = _build_sample_project()
    data = serialize_project(project)
    restored = deserialize_project(data)

    assert [e.value for e in restored.commands.all()] == [e.value for e in project.commands.all()]
    assert [e.value for e in restored.responses.all()] == [e.value for e in project.responses.all()]
    assert len(restored.state_machine) == len(project.state_machine)

    for original, got in zip(project.state_machine.all(), restored.state_machine.all()):
        assert got.id == original.id
        assert got.command_id == original.command_id
        assert got.response_id == original.response_id
        assert got.operation_index == original.operation_index
        assert got.response_check_index == original.response_check_index
        assert got.next_success_id == original.next_success_id
        assert got.next_failure_id == original.next_failure_id
        assert got.retry_count == original.retry_count
        assert got.timeout_sec == original.timeout_sec
        assert got.delay_ms == original.delay_ms
        assert got.max_response_length == original.max_response_length
        assert got.min_response_length == original.min_response_length
        assert got.restart_count == original.restart_count
        assert got.restart_flag == original.restart_flag
        assert got.preemptive_flag == original.preemptive_flag


def test_header_reports_correct_counts():
    project = _build_sample_project()
    data = serialize_project(project)

    magic, _ver, _sver, num_cmd, num_resp, num_states, _crc, _reserved = \
        struct.unpack_from(HEADER_FORMAT, data, 0)

    assert magic == MAGIC_NUMBER
    assert num_cmd == 2
    assert num_resp == 1
    assert num_states == 2


def test_corrupted_payload_fails_crc_check():
    project = _build_sample_project()
    data = bytearray(serialize_project(project))
    data[-1] ^= 0xFF

    with pytest.raises(BinaryDeserializationError):
        deserialize_project(bytes(data))


def test_bad_magic_number_is_rejected():
    project = _build_sample_project()
    data = bytearray(serialize_project(project))
    data[0:4] = b"\x00\x00\x00\x00"

    with pytest.raises(BinaryDeserializationError):
        deserialize_project(bytes(data))


def test_out_of_range_id_raises_serialization_error():
    project = GsmProject()
    project.state_machine.add_state("HUGE", command_id=70000)

    with pytest.raises(BinarySerializationError):
        serialize_project(project)
