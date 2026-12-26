"""The live view a controller asked for."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .audio_request import HomeKitSecureVideoAudioRequest
    from .video_request import HomeKitSecureVideoVideoRequest


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoStreamRequest:
    """The live view a controller asked for."""

    address: str
    video: HomeKitSecureVideoVideoRequest
    audio: HomeKitSecureVideoAudioRequest | None = None
