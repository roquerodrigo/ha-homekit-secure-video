"""Statuses a HomeKit Data Stream response carries."""

from enum import IntEnum


class HomeKitSecureVideoDataStreamStatus(IntEnum):
    """Status a response carries."""

    SUCCESS = 0
    OUT_OF_MEMORY = 1
    TIMEOUT = 2
    HEADER_ERROR = 3
    PAYLOAD_ERROR = 4
    MISSING_PROTOCOL = 5
    PROTOCOL_SPECIFIC_ERROR = 6
