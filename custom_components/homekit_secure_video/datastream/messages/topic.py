"""Topics of the messages of a HomeKit Data Stream."""

from enum import StrEnum


class HomeKitSecureVideoDataStreamTopic(StrEnum):
    """Topics grouped by the protocol they belong to."""

    HELLO = "hello"
    OPEN = "open"
    DATA = "data"
    ACK = "ack"
    CLOSE = "close"
