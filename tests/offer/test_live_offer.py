import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.offer import build_live_offer
from custom_components.homekit_secure_video.offer.offer_limits import (
    HomeKitSecureVideoOfferLimits,
)

UNKNOWN = HomeKitSecureVideoSourceProfile()


def _resolutions(width, height, fps, profile=UNKNOWN):
    limits = HomeKitSecureVideoOfferLimits(width, height, fps)
    return build_live_offer(profile, limits, "192.0.2.1")["video"]["resolutions"]


def test_the_limits_are_honoured():
    assert _resolutions(1280, 720, 30) == [
        [1280, 720, 30],
        [960, 540, 30],
        [640, 360, 30],
        [320, 240, 15],
    ]


def test_a_low_frame_rate_lowers_every_resolution_and_drops_none():
    resolutions = _resolutions(1920, 1080, 10)

    assert len(resolutions) == 5
    assert {fps for *_, fps in resolutions} == {10}


def test_a_limit_below_every_resolution_still_offers_one():
    assert _resolutions(100, 100, 30) == [[320, 240, 30]]


def test_a_square_camera_is_offered_square_pictures():
    profile = HomeKitSecureVideoSourceProfile(width=1536, height=1536)

    assert _resolutions(1920, 1080, 30, profile)[0] == [1080, 1080, 30]


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("address", "192.0.2.1"),
        ("srtp", True),
        ("stream_count", 8),
        # AAC-ELD needs libfdk_aac, which the Home Assistant ffmpeg build lacks.
        (
            "audio",
            {"codecs": [{"type": "OPUS", "samplerate": rate} for rate in (8, 16, 24)]},
        ),
    ],
)
def test_the_rest_of_the_offer_is_fixed(key, expected):
    limits = HomeKitSecureVideoOfferLimits(1920, 1080, 30)

    assert build_live_offer(UNKNOWN, limits, "192.0.2.1")[key] == expected
