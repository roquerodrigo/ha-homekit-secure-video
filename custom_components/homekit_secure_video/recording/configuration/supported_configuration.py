"""The recording configurations this accessory offers to HomeKit."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .audio_codec import HomeKitSecureVideoRecordingAudioCodec
    from .audio_sample_rate import HomeKitSecureVideoAudioSampleRate
    from .event_trigger import HomeKitSecureVideoEventTrigger


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoSupportedConfiguration:
    """The recording configurations this accessory offers to HomeKit."""

    prebuffer_milliseconds: int
    fragment_milliseconds: int
    event_triggers: tuple[HomeKitSecureVideoEventTrigger, ...]
    resolutions: tuple[tuple[int, int, int], ...]
    video_profiles: tuple[int, ...]
    video_levels: tuple[int, ...]
    audio_codecs: tuple[HomeKitSecureVideoRecordingAudioCodec, ...]
    audio_sample_rates: tuple[HomeKitSecureVideoAudioSampleRate, ...]
