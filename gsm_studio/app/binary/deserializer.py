"""
deserializer.py
===============
Unpacks a gsmConfig.bin buffer back into a GsmProject (inverse of
serializer.serialize_project).
"""

from __future__ import annotations

import struct
import logging
from typing import Optional

from gsm_studio.app.models.project import GsmProject
from gsm_studio.app.models.state_entry import StateEntry
from gsm_studio.app.binary.constants import (
    MAGIC_NUMBER,
    NA_UINT16,
    HEADER_FORMAT,
    HEADER_SIZE,
    STATE_RECORD_FORMAT,
    STATE_RECORD_SIZE,
    FLAG_RESTART,
    FLAG_PREEMPTIVE,
)
from gsm_studio.app.binary.crc import compute_crc32

log = logging.getLogger(__name__)


class BinaryDeserializationError(Exception):
    """Raised when a buffer is not a valid gsmConfig.bin."""


def _na_or_none(value: int) -> Optional[int]:
    return None if value == NA_UINT16 else value


def _unpack_string_table(buf: bytes, offset: int, count: int) -> tuple[list[tuple[int, str]], int]:
    entries: list[tuple[int, str]] = []
    for _ in range(count):
        entry_id, length = struct.unpack_from("<HH", buf, offset)
        offset += 4
        value = buf[offset:offset + length].decode("utf-8")
        offset += length
        entries.append((entry_id, value))
    return entries, offset


def deserialize_project(data: bytes) -> GsmProject:
    """Unpack a gsmConfig.bin buffer into a GsmProject."""
    if len(data) < HEADER_SIZE:
        raise BinaryDeserializationError("Buffer too small to contain a header")

    (magic, _version, _structure_version, num_commands, num_responses,
     num_states, crc, _reserved) = struct.unpack_from(HEADER_FORMAT, data, 0)

    if magic != MAGIC_NUMBER:
        raise BinaryDeserializationError(f"Bad magic number: 0x{magic:08X}")

    payload = data[HEADER_SIZE:]
    actual_crc = compute_crc32(payload)
    if actual_crc != crc:
        raise BinaryDeserializationError(
            f"CRC32 mismatch: header says 0x{crc:08X}, computed 0x{actual_crc:08X}"
        )

    project = GsmProject()
    offset = 0

    commands, offset = _unpack_string_table(payload, offset, num_commands)
    for entry_id, value in commands:
        project.commands.load_entry(entry_id, value)

    responses, offset = _unpack_string_table(payload, offset, num_responses)
    for entry_id, value in responses:
        project.responses.load_entry(entry_id, value)

    for _ in range(num_states):
        fields = struct.unpack_from(STATE_RECORD_FORMAT, payload, offset)
        offset += STATE_RECORD_SIZE
        (state_id, command_id, response_id, operation_index, response_check_index,
         next_success_id, next_failure_id, retry_count, timeout_sec, delay_ms,
         max_response_length, min_response_length, restart_count, flags) = fields

        state = StateEntry(
            id=state_id,
            name=f"STATE_{state_id}",
            command_id=_na_or_none(command_id),
            response_id=_na_or_none(response_id),
            operation_index=_na_or_none(operation_index),
            response_check_index=_na_or_none(response_check_index),
            next_success_id=_na_or_none(next_success_id),
            next_failure_id=_na_or_none(next_failure_id),
            retry_count=retry_count,
            timeout_sec=timeout_sec,
            delay_ms=delay_ms,
            max_response_length=max_response_length,
            min_response_length=min_response_length,
            restart_count=restart_count,
            restart_flag=bool(flags & FLAG_RESTART),
            preemptive_flag=bool(flags & FLAG_PREEMPTIVE),
        )
        project.state_machine.load_state(state)

    return project
