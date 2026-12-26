"""Names of the protocols a HomeKit Data Stream carries."""

from enum import StrEnum


class HomeKitSecureVideoDataStreamProtocolName(StrEnum):
    """Protocols carried over a HomeKit Data Stream."""

    CONTROL = "control"
    DATA_SEND = "dataSend"
    TARGET_CONTROL = "targetControl"
