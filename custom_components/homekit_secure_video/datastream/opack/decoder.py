"""Reads values in OPACK, the binary format of the data stream messages."""

import struct
from typing import TYPE_CHECKING, Final

from ..exceptions import HomeKitSecureVideoOpackError
from .tags import (
    TAG_ARRAY_START,
    TAG_ARRAY_TERMINATED,
    TAG_BYTES_LENGTH8,
    TAG_BYTES_LENGTH64,
    TAG_BYTES_START,
    TAG_BYTES_STOP,
    TAG_DATE,
    TAG_DICT_START,
    TAG_DICT_TERMINATED,
    TAG_FALSE,
    TAG_FLOAT32,
    TAG_FLOAT64,
    TAG_INT8,
    TAG_INT16,
    TAG_INT32,
    TAG_INT64,
    TAG_INT_MINUS_ONE,
    TAG_NULL,
    TAG_POINTER_START,
    TAG_POINTER_STOP,
    TAG_SMALL_INT_START,
    TAG_SMALL_INT_STOP,
    TAG_STRING_LENGTH8,
    TAG_STRING_LENGTH64,
    TAG_STRING_START,
    TAG_STRING_STOP,
    TAG_TERMINATOR,
    TAG_TRUE,
    TAG_UUID,
)
from .terminator import HomeKitSecureVideoOpackTerminator

if TYPE_CHECKING:
    from .opack_value import OpackValue

_APPLE_EPOCH_OFFSET_SECONDS: Final = 978307200

# Data stream messages nest a handful of levels; the ceiling only exists so a
# payload built to nest thousands raises the codec error instead of a
# RecursionError, which is the one failure the connection cannot catch.
MAX_NESTING_DEPTH: Final = 32

_TERMINATOR: Final = HomeKitSecureVideoOpackTerminator()

_FIXED_WIDTH_FORMATS: Final[dict[int, str]] = {
    TAG_INT8: "<b",
    TAG_INT16: "<h",
    TAG_INT32: "<i",
    TAG_INT64: "<q",
    TAG_FLOAT32: "<f",
    TAG_FLOAT64: "<d",
}


def decode(data: bytes) -> OpackValue:
    """Decode the OPACK representation of a single value."""
    value, index = _decode_value(data, 0, [], 0)
    if index != len(data):
        message = f"Failed to decode OPACK: {len(data) - index} trailing bytes"
        raise HomeKitSecureVideoOpackError(message)
    if isinstance(value, HomeKitSecureVideoOpackTerminator):
        message = "Failed to decode OPACK: unexpected terminator"
        raise HomeKitSecureVideoOpackError(message)
    return value


def _decode_value(  # noqa: PLR0911, PLR0912 -- one branch per OPACK tag range
    data: bytes, index: int, tracked: list[OpackValue], depth: int
) -> tuple[OpackValue | HomeKitSecureVideoOpackTerminator, int]:
    """
    Decode one value, returning it and the index just past it.

    ``tracked`` collects every scalar decoded so far: a back-reference tag
    (0xA0-0xCF) carries the position of an earlier value in that list, so the
    order values are appended in has to match what the peer's encoder assumed.
    """
    tag = _read_tag(data, index)
    index += 1

    if tag == TAG_NULL:
        return None, index
    if tag == TAG_TERMINATOR:
        return _TERMINATOR, index
    if tag in (TAG_TRUE, TAG_FALSE):
        boolean = tag == TAG_TRUE
        tracked.append(boolean)
        return boolean, index
    if tag == TAG_INT_MINUS_ONE:
        tracked.append(-1)
        return -1, index
    if TAG_SMALL_INT_START <= tag <= TAG_SMALL_INT_STOP:
        small_int = tag - TAG_SMALL_INT_START
        tracked.append(small_int)
        return small_int, index
    if tag in _FIXED_WIDTH_FORMATS:
        return _decode_fixed_width(data, index, tag, tracked)
    if tag == TAG_DATE:
        return _decode_date(data, index, tracked)
    if tag == TAG_UUID:
        uuid_bytes = _read(data, index, 16)
        tracked.append(uuid_bytes)
        return uuid_bytes, index + 16
    if TAG_STRING_START <= tag <= TAG_STRING_STOP:
        return _decode_string(data, index, tag - TAG_STRING_START, tracked)
    if TAG_STRING_LENGTH8 <= tag <= TAG_STRING_LENGTH64:
        length, index = _decode_length(data, index, tag - TAG_STRING_LENGTH8)
        return _decode_string(data, index, length, tracked)
    if TAG_BYTES_START <= tag <= TAG_BYTES_STOP:
        return _decode_bytes(data, index, tag - TAG_BYTES_START, tracked)
    if TAG_BYTES_LENGTH8 <= tag <= TAG_BYTES_LENGTH64:
        length, index = _decode_length(data, index, tag - TAG_BYTES_LENGTH8)
        return _decode_bytes(data, index, length, tracked)
    if TAG_POINTER_START <= tag <= TAG_POINTER_STOP:
        return _decode_pointer(tag - TAG_POINTER_START, tracked), index
    if TAG_ARRAY_START <= tag <= TAG_ARRAY_TERMINATED:
        return _decode_array(data, index, tag, tracked, depth + 1)
    if TAG_DICT_START <= tag <= TAG_DICT_TERMINATED:
        return _decode_dict(data, index, tag, tracked, depth + 1)

    message = f"Failed to decode OPACK: unknown tag 0x{tag:02x} at offset {index - 1}"
    raise HomeKitSecureVideoOpackError(message)


def _decode_fixed_width(
    data: bytes, index: int, tag: int, tracked: list[OpackValue]
) -> tuple[OpackValue, int]:
    """Decode one of the fixed-width numeric forms."""
    number_format = _FIXED_WIDTH_FORMATS[tag]
    width = struct.calcsize(number_format)
    value: int | float = struct.unpack(number_format, _read(data, index, width))[0]
    tracked.append(value)
    return value, index + width


def _decode_date(
    data: bytes, index: int, tracked: list[OpackValue]
) -> tuple[float, int]:
    """Decode an Apple epoch timestamp into a Unix timestamp."""
    seconds: float = struct.unpack("<d", _read(data, index, 8))[0]
    timestamp = seconds + _APPLE_EPOCH_OFFSET_SECONDS
    tracked.append(timestamp)
    return timestamp, index + 8


def _decode_length(data: bytes, index: int, width_index: int) -> tuple[int, int]:
    """Decode an 8/16/32/64-bit little-endian length field."""
    number_format = ("<B", "<H", "<I", "<Q")[width_index]
    width = struct.calcsize(number_format)
    length: int = struct.unpack(number_format, _read(data, index, width))[0]
    return length, index + width


def _decode_string(
    data: bytes, index: int, length: int, tracked: list[OpackValue]
) -> tuple[str, int]:
    """Decode a UTF-8 string of the given length."""
    try:
        value = _read(data, index, length).decode("utf-8")
    except UnicodeDecodeError as exception:
        message = f"Failed to decode OPACK: invalid UTF-8 at offset {index}"
        raise HomeKitSecureVideoOpackError(message) from exception
    tracked.append(value)
    return value, index + length


def _decode_bytes(
    data: bytes, index: int, length: int, tracked: list[OpackValue]
) -> tuple[bytes, int]:
    """Decode a byte string of the given length."""
    value = _read(data, index, length)
    tracked.append(value)
    return value, index + length


def _decode_pointer(pointer: int, tracked: list[OpackValue]) -> OpackValue:
    """Resolve a back-reference to an earlier scalar."""
    if pointer >= len(tracked):
        message = (
            f"Failed to decode OPACK: back-reference {pointer} "
            f"past the {len(tracked)} values seen"
        )
        raise HomeKitSecureVideoOpackError(message)
    return tracked[pointer]


def _decode_array(
    data: bytes, index: int, tag: int, tracked: list[OpackValue], depth: int
) -> tuple[list[OpackValue], int]:
    """Decode an inline or terminated array."""
    _guard_depth(depth)
    elements: list[OpackValue] = []
    if tag == TAG_ARRAY_TERMINATED:
        while True:
            element, index = _decode_value(data, index, tracked, depth)
            if isinstance(element, HomeKitSecureVideoOpackTerminator):
                return elements, index
            elements.append(element)

    for _ in range(tag - TAG_ARRAY_START):
        element, index = _decode_value(data, index, tracked, depth)
        if isinstance(element, HomeKitSecureVideoOpackTerminator):
            message = "Failed to decode OPACK: terminator inside a sized array"
            raise HomeKitSecureVideoOpackError(message)
        elements.append(element)
    return elements, index


def _decode_dict(
    data: bytes, index: int, tag: int, tracked: list[OpackValue], depth: int
) -> tuple[dict[str, OpackValue], int]:
    """Decode an inline or terminated dictionary."""
    _guard_depth(depth)
    entries: dict[str, OpackValue] = {}
    terminated = tag == TAG_DICT_TERMINATED
    remaining = -1 if terminated else tag - TAG_DICT_START

    while terminated or remaining > 0:
        key, index = _decode_value(data, index, tracked, depth)
        if isinstance(key, HomeKitSecureVideoOpackTerminator):
            if terminated:
                return entries, index
            message = "Failed to decode OPACK: terminator inside a sized dictionary"
            raise HomeKitSecureVideoOpackError(message)
        if not isinstance(key, str):
            message = (
                f"Failed to decode OPACK: dictionary key is a "
                f"{type(key).__name__}, expected a string"
            )
            raise HomeKitSecureVideoOpackError(message)

        value, index = _decode_value(data, index, tracked, depth)
        if isinstance(value, HomeKitSecureVideoOpackTerminator):
            message = "Failed to decode OPACK: terminator where a value was expected"
            raise HomeKitSecureVideoOpackError(message)
        entries[key] = value
        remaining -= 1

    return entries, index


def _guard_depth(depth: int) -> None:
    """Fail before the interpreter does on a payload built to nest deeply."""
    if depth > MAX_NESTING_DEPTH:
        message = f"Failed to decode OPACK: nested past {MAX_NESTING_DEPTH} levels"
        raise HomeKitSecureVideoOpackError(message)


def _read_tag(data: bytes, index: int) -> int:
    """Read the tag byte at the given index."""
    return _read(data, index, 1)[0]


def _read(data: bytes, index: int, length: int) -> bytes:
    """Read a slice, failing loudly when the buffer is too short."""
    end = index + length
    if end > len(data):
        message = (
            f"Failed to decode OPACK: needed {length} bytes at offset {index}, "
            f"only {max(0, len(data) - index)} remain"
        )
        raise HomeKitSecureVideoOpackError(message)
    return data[index:end]
