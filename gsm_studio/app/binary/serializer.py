"""
serializer.py
=============
Packs a GsmProject into the gsmConfig.bin binary layout (see constants.py).
"""

from __future__ import annotations

import struct
import logging
from typing import Iterable, Optional

from gsm_studio.app.models.project import GsmProject
from gsm_studio.app.models.library_entry import LibraryEntry
from gsm_studio.app.binary.constants import (
    MAGIC_NUMBER,
    FORMAT_VERSION,
    STRUCTURE_VERSION,
    NA_UINT16,
    HEADER_FORMAT,
    STATE_RECORD_FORMAT,
    FLAG_RESTART,
    FLAG_PREEMPTIVE,
)
from gsm_studio.app.binary.crc import compute_crc32

log = logging.getLogger(__name__)


class BinarySerializationError(Exception):
    """Raised when a project cannot be represented in the binary format."""


def _id_or_na(value: Optional[int]) -> int:
    if value is None:
        return NA_UINT16
    if not (0 <= value < NA_UINT16):
        raise BinarySerializationError(f"ID {value} out of range for a 16-bit binary field")
    return value


def _pack_string_table(entries: Iterable[LibraryEntry]) -> bytes:
    out = bytearray()
    for entry in entries:
        encoded = entry.value.encode("utf-8")
        if entry.id >= NA_UINT16:
            raise BinarySerializationError(f"Entry ID {entry.id} exceeds binary field limits")
        if len(encoded) > 0xFFFF:
            raise BinarySerializationError(f"String '{entry.value}' exceeds 65535 bytes")
        out += struct.pack("<HH", entry.id, len(encoded))
        out += encoded
    return bytes(out)


def _pack_state_table(states) -> bytes:
    out = bytearray()
    for s in states:
        flags = (FLAG_RESTART if s.restart_flag else 0) | (FLAG_PREEMPTIVE if s.preemptive_flag else 0)
        out += struct.pack(
            STATE_RECORD_FORMAT,
            _id_or_na(s.id),
            _id_or_na(s.command_id),
            _id_or_na(s.response_id),
            _id_or_na(s.operation_index),
            _id_or_na(s.response_check_index),
            _id_or_na(s.next_success_id),
            _id_or_na(s.next_failure_id),
            s.retry_count & 0xFF,
            s.timeout_sec & 0xFFFF,
            s.delay_ms & 0xFFFF,
            s.max_response_length & 0xFFFF,
            s.min_response_length & 0xFFFF,
            s.restart_count & 0xFF,
            flags,
        )
    return bytes(out)


def serialize_project(project: GsmProject) -> bytes:
    """Pack a GsmProject into the gsmConfig.bin binary layout."""
    commands = project.commands.all()
    responses = project.responses.all()
    states = project.state_machine.all()

    payload = bytearray()
    payload += _pack_string_table(commands)
    payload += _pack_string_table(responses)
    payload += _pack_state_table(states)

    crc = compute_crc32(bytes(payload))

    header = struct.pack(
        HEADER_FORMAT,
        MAGIC_NUMBER,
        FORMAT_VERSION,
        STRUCTURE_VERSION,
        len(commands),
        len(responses),
        len(states),
        crc,
        b"\x00" * 8,
    )

    return header + bytes(payload)
