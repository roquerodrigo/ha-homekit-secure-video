"""Conversion between a message and the payload of a frame."""

from typing import TYPE_CHECKING

from ..exceptions import HomeKitSecureVideoDataStreamError
from ..opack import decode, encode
from .message import HomeKitSecureVideoDataStreamMessage
from .message_type import HomeKitSecureVideoDataStreamMessageType
from .status import HomeKitSecureVideoDataStreamStatus

if TYPE_CHECKING:
    from ..opack import OpackValue

_TOPIC_KEY_BY_TYPE = {
    HomeKitSecureVideoDataStreamMessageType.EVENT: "event",
    HomeKitSecureVideoDataStreamMessageType.REQUEST: "request",
    HomeKitSecureVideoDataStreamMessageType.RESPONSE: "response",
}


def decode_message(payload: bytes) -> HomeKitSecureVideoDataStreamMessage:
    """Read the header and message halves of a frame payload."""
    if not payload:
        message = "Failed to read a data stream message: empty payload"
        raise HomeKitSecureVideoDataStreamError(message)

    header_length = payload[0]
    header_end = 1 + header_length
    if header_end > len(payload):
        message = (
            f"Failed to read a data stream message: header of "
            f"{header_length} bytes does not fit the payload"
        )
        raise HomeKitSecureVideoDataStreamError(message)

    header = decode(payload[1:header_end])
    body = decode(payload[header_end:])
    if not isinstance(header, dict) or not isinstance(body, dict):
        message = (
            "Failed to read a data stream message: header or body is not a dictionary"
        )
        raise HomeKitSecureVideoDataStreamError(message)

    protocol = header.get("protocol")
    if not isinstance(protocol, str):
        message = "Failed to read a data stream message: no protocol in the header"
        raise HomeKitSecureVideoDataStreamError(message)

    for message_type, topic_key in _TOPIC_KEY_BY_TYPE.items():
        topic = header.get(topic_key)
        if isinstance(topic, str):
            return HomeKitSecureVideoDataStreamMessage(
                message_type=message_type,
                protocol=protocol,
                topic=topic,
                payload=body,
                identifier=_optional_int(header.get("id")),
                status=_optional_status(header.get("status")),
            )

    message = (
        "Failed to read a data stream message: header names no event, "
        "request or response"
    )
    raise HomeKitSecureVideoDataStreamError(message)


def encode_message(message: HomeKitSecureVideoDataStreamMessage) -> bytes:
    """Write a message as the payload of a frame."""
    header: dict[str, OpackValue] = {
        "protocol": message.protocol,
        _TOPIC_KEY_BY_TYPE[message.message_type]: message.topic,
    }
    if message.identifier is not None:
        header["id"] = message.identifier
    if message.status is not None:
        header["status"] = int(message.status)

    encoded_header = encode(header)
    return bytes([len(encoded_header)]) + encoded_header + encode(message.payload)


def _optional_int(value: OpackValue) -> int | None:
    """Return the value when it is an integer, and None otherwise."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _optional_status(value: OpackValue) -> HomeKitSecureVideoDataStreamStatus | None:
    """Return the value as a status, keeping unknown codes out."""
    status = _optional_int(value)
    if status is None:
        return None
    try:
        return HomeKitSecureVideoDataStreamStatus(status)
    except ValueError:
        return None
