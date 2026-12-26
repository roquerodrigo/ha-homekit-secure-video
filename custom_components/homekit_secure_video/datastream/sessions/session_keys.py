"""Encryption keys of one HomeKit Data Stream session."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoDataStreamSessionKeys:
    """Encryption keys of one HomeKit Data Stream session."""

    accessory_to_controller: bytes = field(repr=False)
    controller_to_accessory: bytes = field(repr=False)
    accessory_key_salt: bytes = field(repr=False)
