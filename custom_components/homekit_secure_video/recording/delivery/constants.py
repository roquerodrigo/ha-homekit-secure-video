"""Names and limits of the delivery of a recording."""

from typing import Final

DATA_SEND_TYPE_RECORDING: Final = "ipcamera.recording"
DATA_SEND_TARGET_CONTROLLER: Final = "controller"

PACKET_TYPE_MEDIA_INITIALIZATION: Final = "mediaInitialization"
PACKET_TYPE_MEDIA_FRAGMENT: Final = "mediaFragment"

MAX_CHUNK_SIZE: Final = 0x40000
MAX_RECORDING_SECONDS: Final = 180
CLOSE_TIMEOUT_SECONDS: Final = 12
