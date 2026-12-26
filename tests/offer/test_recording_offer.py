import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.offer import build_recording_offer
from custom_components.homekit_secure_video.offer.offer_limits import (
    HomeKitSecureVideoOfferLimits,
)
from custom_components.homekit_secure_video.recording.configuration import (
    HomeKitSecureVideoAudioSampleRate,
    HomeKitSecureVideoEventTrigger,
    HomeKitSecureVideoRecordingAudioCodec,
    HomeKitSecureVideoSupportedConfiguration,
)

UNKNOWN = HomeKitSecureVideoSourceProfile()


def _offer(profile=UNKNOWN, max_width=1920, max_height=1080, max_fps=30):
    return build_recording_offer(
        profile, HomeKitSecureVideoOfferLimits(max_width, max_height, max_fps)
    )


def test_the_offer_is_narrow():
    """HomeKit fails to choose at all when it is offered too much."""
    assert _offer() == HomeKitSecureVideoSupportedConfiguration(
        prebuffer_milliseconds=4000,
        fragment_milliseconds=4000,
        event_triggers=(HomeKitSecureVideoEventTrigger.MOTION,),
        resolutions=((1280, 720, 30), (1920, 1080, 30)),
        video_profiles=(1,),
        video_levels=(0, 1, 2),
        audio_codecs=(HomeKitSecureVideoRecordingAudioCodec.AAC_LC,),
        audio_sample_rates=(HomeKitSecureVideoAudioSampleRate.KHZ_32,),
    )


@pytest.mark.parametrize(
    ("sent", "limit", "offered"),
    [
        (10.0, 30, 15),
        (15.0, 30, 15),
        (20.0, 30, 15),
        (25.0, 30, 15),
        (30.0, 30, 30),
        (60.0, 30, 30),
        (30.0, 20, 15),
        (30.0, 10, 15),
        (None, 30, 30),
    ],
)
def test_only_rates_a_hub_takes_are_offered(sent, limit, offered):
    """A hub leaves the selection unwritten for 10 or 20 fps; 15 and 30 work."""
    offer = _offer(HomeKitSecureVideoSourceProfile(frame_rate=sent), max_fps=limit)

    assert {fps for *_, fps in offer.resolutions} == {offered}


def test_the_size_limits_are_honoured():
    assert _offer(max_width=1280, max_height=720).resolutions == ((1280, 720, 30),)


def test_the_offer_is_never_empty():
    assert _offer(max_width=320, max_height=240).resolutions == ((1280, 720, 30),)


def test_a_square_camera_is_offered_square_pictures():
    square = HomeKitSecureVideoSourceProfile(width=1536, height=1536)

    assert _offer(square).resolutions == ((720, 720, 30), (1080, 1080, 30))
