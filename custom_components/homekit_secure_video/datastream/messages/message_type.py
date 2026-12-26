"""Kinds of HomeKit Data Stream messages."""

from enum import IntEnum


class HomeKitSecureVideoDataStreamMessageType(IntEnum):
    """Kind of a HomeKit Data Stream message."""

    EVENT = 1
    REQUEST = 2
    RESPONSE = 3
