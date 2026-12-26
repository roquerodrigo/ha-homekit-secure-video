"""Wire constants of the HomeKit Data Stream protocol."""

from typing import Final

FRAME_TYPE: Final = 0x01
FRAME_HEADER_LENGTH: Final = 4
AUTH_TAG_LENGTH: Final = 16
NONCE_LENGTH: Final = 8
KEY_SALT_LENGTH: Final = 32
MAX_PAYLOAD_LENGTH: Final = 0xFFFFF

PROTOCOL_VERSION: Final = "1.0"
CONNECT_TIMEOUT_SECONDS: Final = 10
CLOSE_TIMEOUT_SECONDS: Final = 5
HELLO_TIMEOUT_SECONDS: Final = 10

ACCESSORY_TO_CONTROLLER_INFO: Final = b"HDS-Read-Encryption-Key"
CONTROLLER_TO_ACCESSORY_INFO: Final = b"HDS-Write-Encryption-Key"
