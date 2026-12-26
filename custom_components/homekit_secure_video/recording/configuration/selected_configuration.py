"""The recording configuration HomeKit picked for this accessory."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .audio_codec import HomeKitSecureVideoRecordingAudioCodec
    from .audio_sample_rate import HomeKitSecureVideoAudioSampleRate


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoSelectedConfiguration:
    """The recording configuration HomeKit picked for this accessory."""

    prebuffer_milliseconds: int
    fragment_milliseconds: int
    width: int
    height: int
    frame_rate: int
    video_profile: int
    video_level: int
    video_bitrate_kbps: int
    iframe_interval_milliseconds: int
    audio_codec: HomeKitSecureVideoRecordingAudioCodec
    audio_channels: int
    audio_sample_rate: HomeKitSecureVideoAudioSampleRate
    audio_bitrate_kbps: int
