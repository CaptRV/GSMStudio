"""
state_entry.py
==============
StateEntry mirrors the firmware's `_gsm_cmd` struct field-for-field so the
binary serializer (Section 1.3) can pack it without any semantic
translation. IDs referenced here (command_id, response_id,
operation_index, response_check_index, next_success_id, next_failure_id)
are foreign keys into the project's libraries / state machine — never
strings, per the spec's relational data-model requirement.

`None` represents the firmware's NA sentinel (no command / no response
check / no further transition).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class StateEntry:
    """A single row of the GSM state machine."""

    id: int
    name: str

    command_id: Optional[int] = None
    response_id: Optional[int] = None
    operation_index: Optional[int] = None
    response_check_index: Optional[int] = None

    next_success_id: Optional[int] = None
    next_failure_id: Optional[int] = None

    retry_count: int = 0
    timeout_sec: int = 0
    delay_ms: int = 0
    max_response_length: int = 0
    min_response_length: int = 0

    restart_count: int = 0
    restart_flag: bool = False
    preemptive_flag: bool = False

    description: str = ""
