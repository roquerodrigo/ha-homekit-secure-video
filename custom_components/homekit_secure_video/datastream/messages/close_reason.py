"""Reasons a dataSend stream is closed for."""

from enum import IntEnum


class HomeKitSecureVideoDataStreamCloseReason(IntEnum):
    """Reason a dataSend stream was closed."""

    NORMAL = 0
    NOT_ALLOWED = 1
    BUSY = 2
    CANCELLED = 3
    UNSUPPORTED = 4
    UNEXPECTED_FAILURE = 5
    TIMEOUT = 6
    BAD_DATA = 7
    PROTOCOL_ERROR = 8
    INVALID_CONFIGURATION = 9
