"""What HomeKit is offered to watch live."""

from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from .catalogue import (
    SQUARE_SUPPORTED_RESOLUTIONS,
    SUPPORTED_RESOLUTIONS,
    catalogue_for_source,
)
from .codecs import VIDEO_LEVELS, VIDEO_PROFILES
from .limits import limited_frame_rate, limited_resolutions

if TYPE_CHECKING:
    from ..models import HomeKitSecureVideoSourceProfile
    from .offer_limits import HomeKitSecureVideoOfferLimits

type LiveOfferValue = (
    bool | int | str | bytes | list[LiveOfferValue] | Mapping[str, LiveOfferValue]
)

# HomeKit expects a camera to serve several streams at once — a phone, a Mac
# and the hub can all be watching.
STREAM_COUNT: Final = 8

# AAC-ELD needs libfdk_aac, which the Home Assistant ffmpeg build does
# not carry; offering a codec that cannot be produced leaves HomeKit
# negotiating silence.
STREAMING_AUDIO_CODEC: Final = "OPUS"
# iOS asks for 24 kHz and watchOS for 8 kHz.
STREAMING_AUDIO_SAMPLE_RATES_KHZ: Final = (8, 16, 24)


def build_live_offer(
    source_profile: HomeKitSecureVideoSourceProfile,
    limits: HomeKitSecureVideoOfferLimits,
    stream_address: str,
) -> dict[str, LiveOfferValue]:
    """
    Return the offer in the shape HAP-python takes.

    The frame rate limit lowers the rate of each resolution rather than dropping
    the ones that exceed it: every entry but the Apple Watch one is 30 fps, so
    filtering on it leaves HomeKit a camera that advertises a thumbnail, or
    nothing at all.
    """
    resolutions = limited_resolutions(
        catalogue_for_source(
            SUPPORTED_RESOLUTIONS, SQUARE_SUPPORTED_RESOLUTIONS, source_profile
        ),
        source_profile,
        limits,
        limited_frame_rate(source_profile, limits.max_fps),
    )
    return {
        "video": {
            "codec": {"profiles": list(VIDEO_PROFILES), "levels": list(VIDEO_LEVELS)},
            "resolutions": [list(resolution) for resolution in resolutions],
        },
        "audio": {
            "codecs": [
                {"type": STREAMING_AUDIO_CODEC, "samplerate": sample_rate}
                for sample_rate in STREAMING_AUDIO_SAMPLE_RATES_KHZ
            ],
        },
        "address": stream_address,
        "srtp": True,
        "stream_count": STREAM_COUNT,
    }
