"""Writes values in OPACK, the binary format of the data stream messages."""

import struct
from typing import TYPE_CHECKING, Final

from ..exceptions import HomeKitSecureVideoOpackError
from .tags import (
    TAG_ARRAY_START,
    TAG_ARRAY_TERMINATED,
    TAG_BYTES_LENGTH8,
    TAG_BYTES_START,
    TAG_DICT_START,
    TAG_DICT_TERMINATED,
    TAG_FALSE,
    TAG_FLOAT64,
    TAG_INT8,
    TAG_INT16,
    TAG_INT32,
    TAG_INT64,
    TAG_INT_MINUS_ONE,
    TAG_NULL,
    TAG_SMALL_INT_START,
    TAG_STRING_LENGTH8,
    TAG_STRING_START,
    TAG_TERMINATOR,
    TAG_TRUE,
)

if TYPE_CHECKING:
    from .opack_value import OpackValue

INLINE_LENGTH_LIMIT: Final = 32
MAX_INLINE_ARRAY_LENGTH: Final = 12
MAX_INLINE_DICT_LENGTH: Final = 14

# The controller decodes 0x08+n as the integer n, and HAP-NodeJS stops its own
# decoder one tag short of 39 — so 39 is written as an int8 instead of the
# one-byte form no peer is guaranteed to read back.
MAX_SMALL_INT: Final = 38

_INT8_MIN: Final = -128
_INT8_MAX: Final = 127
_INT16_MIN: Final = -32768
_INT16_MAX: Final = 32767
_INT32_MIN: Final = -2147483648
_INT32_MAX: Final = 2147483647
_LENGTH8_MAX: Final = 0xFF
_LENGTH16_MAX: Final = 0xFFFF
_LENGTH32_MAX: Final = 0xFFFFFFFF


def encode(value: OpackValue) -> bytes:
    """Encode a value into its OPACK representation."""
    parts: list[bytes] = []
    _encode_value(value, parts)
    return b"".join(parts)


def _encode_value(value: OpackValue, parts: list[bytes]) -> None:
    """
    Append the OPACK representation of one value.

    Values are never written as back-references (tags 0xA0-0xCF). The
    back-reference index counts every scalar the *decoder* has seen, and
    HAP-NodeJS's writer skips booleans while its reader tracks them — so the
    two sides disagree on the index the moment a payload carries a boolean.
    Writing values out in full costs a few bytes and cannot desynchronise.
    """
    if value is None:
        parts.append(bytes([TAG_NULL]))
    elif isinstance(value, bool):
        parts.append(bytes([TAG_TRUE if value else TAG_FALSE]))
    elif isinstance(value, int):
        _encode_int(value, parts)
    elif isinstance(value, float):
        parts.append(bytes([TAG_FLOAT64]) + struct.pack("<d", value))
    elif isinstance(value, str):
        _encode_string(value, parts)
    elif isinstance(value, bytes):
        _encode_bytes(value, parts)
    elif isinstance(value, list):
        _encode_array(value, parts)
    elif isinstance(value, dict):
        _encode_dict(value, parts)
    else:
        # Unreachable for a well-typed OpackValue; kept because a wrong value
        # here would otherwise be encoded as nothing at all.
        message = f"Failed to encode OPACK: unsupported type {type(value).__name__}"  # type: ignore[unreachable]
        raise HomeKitSecureVideoOpackError(message)


def _encode_int(value: int, parts: list[bytes]) -> None:
    """Append the smallest integer representation that fits the value."""
    if value == -1:
        parts.append(bytes([TAG_INT_MINUS_ONE]))
    elif 0 <= value <= MAX_SMALL_INT:
        parts.append(bytes([TAG_SMALL_INT_START + value]))
    elif _INT8_MIN <= value <= _INT8_MAX:
        parts.append(bytes([TAG_INT8]) + struct.pack("<b", value))
    elif _INT16_MIN <= value <= _INT16_MAX:
        parts.append(bytes([TAG_INT16]) + struct.pack("<h", value))
    elif _INT32_MIN <= value <= _INT32_MAX:
        parts.append(bytes([TAG_INT32]) + struct.pack("<i", value))
    else:
        try:
            packed = struct.pack("<q", value)
        except struct.error as exception:
            message = f"Failed to encode OPACK: integer {value} is out of range"
            raise HomeKitSecureVideoOpackError(message) from exception
        parts.append(bytes([TAG_INT64]) + packed)


def _encode_string(value: str, parts: list[bytes]) -> None:
    """Append a UTF-8 string with the narrowest length prefix."""
    encoded = value.encode("utf-8")
    parts.append(_length_prefix(len(encoded), TAG_STRING_START, TAG_STRING_LENGTH8))
    parts.append(encoded)


def _encode_bytes(value: bytes, parts: list[bytes]) -> None:
    """Append a byte string with the narrowest length prefix."""
    parts.append(_length_prefix(len(value), TAG_BYTES_START, TAG_BYTES_LENGTH8))
    parts.append(value)


def _length_prefix(length: int, inline_start: int, length8_tag: int) -> bytes:
    """Build the tag (and length field) for a string or byte string."""
    if length <= INLINE_LENGTH_LIMIT:
        return bytes([inline_start + length])
    if length <= _LENGTH8_MAX:
        return bytes([length8_tag]) + struct.pack("<B", length)
    if length <= _LENGTH16_MAX:
        return bytes([length8_tag + 1]) + struct.pack("<H", length)
    if length <= _LENGTH32_MAX:
        return bytes([length8_tag + 2]) + struct.pack("<I", length)
    return bytes([length8_tag + 3]) + struct.pack("<Q", length)


def _encode_array(value: list[OpackValue], parts: list[bytes]) -> None:
    """Append an array, inline when short enough and terminated otherwise."""
    terminated = len(value) > MAX_INLINE_ARRAY_LENGTH
    parts.append(
        bytes([TAG_ARRAY_TERMINATED if terminated else TAG_ARRAY_START + len(value)])
    )
    for element in value:
        _encode_value(element, parts)
    if terminated:
        parts.append(bytes([TAG_TERMINATOR]))


def _encode_dict(value: dict[str, OpackValue], parts: list[bytes]) -> None:
    """Append a dictionary, inline when short enough and terminated otherwise."""
    terminated = len(value) > MAX_INLINE_DICT_LENGTH
    parts.append(
        bytes([TAG_DICT_TERMINATED if terminated else TAG_DICT_START + len(value)])
    )
    for key, entry in value.items():
        _encode_value(key, parts)
        _encode_value(entry, parts)
    if terminated:
        parts.append(bytes([TAG_TERMINATOR]))
