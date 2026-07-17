"""
constants.py
============
Binary format constants for gsmConfig.bin.

Layout
------
HEADER (26 bytes, little-endian)::

    4   Magic Number       = 0x47534D43
    2   Format Version
    2   Structure Version
    2   Number of Commands
    2   Number of Responses
    2   Number of States
    4   CRC32 (over everything after the header)
    8   Reserved (zero)

COMMAND / RESPONSE TABLE (repeated per entry)::

    2   Entry ID
    2   String Length
    N   String bytes (UTF-8, no terminator)

STATE TABLE (repeated per state, 25 bytes each, sorted by state ID)::

    2   State ID
    2   Command ID              (0xFFFF = NA)
    2   Response ID              (0xFFFF = NA)
    2   Operation Index          (0xFFFF = NA)
    2   Response Check Index     (0xFFFF = NA)
    2   Next Success State ID    (0xFFFF = NA)
    2   Next Failure State ID    (0xFFFF = NA)
    1   Retry Count
    2   Timeout (seconds)
    2   Delay Between Commands (ms)
    2   Max Response Length
    2   Min Response Length
    1   Restart Count
    1   Flags: bit0=restart_flag, bit1=preemptive_flag

Operations and Response Checks are NOT stored as string tables in the
binary — the firmware owns those indices as a fixed enum/function table,
so only the integer index is ever written (inline in the state record).
"""

from __future__ import annotations

import struct

MAGIC_NUMBER = 0x47534D43
FORMAT_VERSION = 1
STRUCTURE_VERSION = 1

NA_UINT16 = 0xFFFF

FLAG_RESTART = 1 << 0
FLAG_PREEMPTIVE = 1 << 1

HEADER_FORMAT = "<IHHHHHI8s"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)

STATE_RECORD_FORMAT = "<HHHHHHHBHHHHBB"
STATE_RECORD_SIZE = struct.calcsize(STATE_RECORD_FORMAT)
