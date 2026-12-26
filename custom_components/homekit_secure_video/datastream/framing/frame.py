"""One framed chunk of a HomeKit Data Stream connection."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoDataStreamFrame:
    """One framed chunk of a HomeKit Data Stream connection."""

    header: bytes
    ciphertext: bytes
    auth_tag: bytes
