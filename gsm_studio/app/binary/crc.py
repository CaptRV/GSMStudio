"""crc.py — CRC32 helper shared by the serializer and deserializer."""

from __future__ import annotations

import zlib


def compute_crc32(data: bytes) -> int:
    """Return the CRC32 checksum of `data` as an unsigned 32-bit integer."""
    return zlib.crc32(data) & 0xFFFFFFFF
