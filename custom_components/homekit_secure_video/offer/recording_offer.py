"""What HomeKit is offered to record."""

from typing import TYPE_CHECKING, Final

from ..recording.configuration import (
    HomeKitSecureVideoAudioSampleRate,
    HomeKitSecureVideoEventTrigger,
    HomeKitSecureVideoRecordingAudioCodec,
    HomeKitSecureVideoSupportedConfiguration,
)
from .catalogue import (
    RECORDING_RESOLUTIONS,
    SQUARE_RECORDING_RESOLUTIONS,
    catalogue_for_source,
)
from .codecs import VIDEO_LEVELS, VIDEO_PROFILES
from .limits import limited_frame_rate, limited_resolutions

if TYPE_CHECKING:
    from ..models import HomeKitSecureVideoSourceProfile
    from .offer_limits import HomeKitSecureVideoOfferLimits

PREBUFFER_MILLISECONDS: Final = 4000
FRAGMENT_MILLISECONDS: Final = 4000

# A hub simply stops choosing when the recording offer carries a frame rate it
# does not take: a camera advertising its own 10 fps, and another advertising
# its own 20 fps, both left SelectedCameraRecordingConfiguration unwritten and
# recorded nothing, while the same cameras advertising 15 fps recorded
# normally. Only these rates are ever advertised, ascending.
RECORDING_FRAME_RATES: Final = (15, 30)


def build_recording_offer(
    source_profile: HomeKitSecureVideoSourceProfile,
    limits: HomeKitSecureVideoOfferLimits,
) -> HomeKitSecureVideoSupportedConfiguration:
    """Return the recording configurations worth offering for this camera."""
    frame_rate = _advertised_frame_rate(
        limited_frame_rate(source_profile, limits.max_fps)
    )
    return HomeKitSecureVideoSupportedConfiguration(
        prebuffer_milliseconds=PREBUFFER_MILLISECONDS,
        fragment_milliseconds=FRAGMENT_MILLISECONDS,
        event_triggers=(HomeKitSecureVideoEventTrigger.MOTION,),
        resolutions=limited_resolutions(
            catalogue_for_source(
                RECORDING_RESOLUTIONS, SQUARE_RECORDING_RESOLUTIONS, source_profile
            ),
            source_profile,
            limits,
            frame_rate,
        ),
        video_profiles=tuple(profile[0] for profile in VIDEO_PROFILES),
        video_levels=tuple(level[0] for level in VIDEO_LEVELS),
        # The native aac encoder cannot produce AAC-ELD; offering it lets
        # the hub select a codec every recorder start would die on.
        audio_codecs=(HomeKitSecureVideoRecordingAudioCodec.AAC_LC,),
        audio_sample_rates=(HomeKitSecureVideoAudioSampleRate.KHZ_32,),
    )


def _advertised_frame_rate(frame_rate: int) -> int:
    """
    Return the recording frame rate to advertise to HomeKit.

    The camera's own rate is the ceiling, rounded down to a rate a hub
    takes. Re-encoding can raise a slower source to 30 fps, but only by
    duplicating frames: an encode per invented frame, carrying no picture
    that was not already there. One camera cost a whole core doing exactly
    that. Only a camera slower than every accepted rate is raised, to the
    lowest one.
    """
    return max(
        (rate for rate in RECORDING_FRAME_RATES if rate <= frame_rate),
        default=RECORDING_FRAME_RATES[0],
    )
