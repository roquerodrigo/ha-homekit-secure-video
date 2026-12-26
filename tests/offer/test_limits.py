"""The caps are a ceiling on what the camera sends, never a target."""

import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.offer import catalogue_for_source
from custom_components.homekit_secure_video.offer.limits import (
    limited_frame_rate,
    limited_resolutions,
)
from custom_components.homekit_secure_video.offer.offer_limits import (
    HomeKitSecureVideoOfferLimits,
)

CATALOGUE = ((1280, 720, 30), (1920, 1080, 30))
SQUARE_CATALOGUE = (
    (1440, 1440, 30),
    (1080, 1080, 30),
    (720, 720, 30),
    (480, 480, 30),
    (320, 240, 15),
)
UNKNOWN = HomeKitSecureVideoSourceProfile()


def _source(width, height, frame_rate=20.0):
    return HomeKitSecureVideoSourceProfile(
        width=width, height=height, frame_rate=frame_rate
    )


def _limits(max_width, max_height):
    return HomeKitSecureVideoOfferLimits(max_width, max_height, max_fps=30)


FULL_HD = _limits(1920, 1080)


@pytest.mark.parametrize(
    ("source_fps", "max_fps", "expected"),
    [
        (20.0, 30, 20),
        (20.0, 15, 15),
        (30.0, 30, 30),
        (10.0, 30, 10),
        (None, 30, 30),
    ],
)
def test_the_frame_rate_never_exceeds_the_camera_or_the_cap(
    source_fps, max_fps, expected
):
    profile = HomeKitSecureVideoSourceProfile(frame_rate=source_fps)
    assert limited_frame_rate(profile, max_fps) == expected


def test_a_camera_above_the_cap_is_offered_the_cap():
    assert limited_resolutions(CATALOGUE, _source(2880, 1616), FULL_HD, 15) == (
        (1280, 720, 15),
        (1920, 1080, 15),
    )


def test_a_camera_below_the_cap_is_never_offered_more_than_it_sends():
    assert limited_resolutions(CATALOGUE, _source(1280, 720), FULL_HD, 15) == (
        (1280, 720, 15),
    )


def test_a_square_camera_uses_square_resolutions_and_keeps_the_watch_option():
    source = _source(1536, 1536)
    catalogue = catalogue_for_source(CATALOGUE, SQUARE_CATALOGUE, source)
    assert limited_resolutions(
        catalogue,
        source,
        FULL_HD,
        30,
    ) == (
        (1080, 1080, 30),
        (720, 720, 30),
        (480, 480, 30),
        (320, 240, 15),
    )


def test_a_source_at_the_square_threshold_uses_square_resolutions():
    source = _source(1000, 950)
    catalogue = catalogue_for_source(CATALOGUE, SQUARE_CATALOGUE, source)
    assert limited_resolutions(
        catalogue,
        source,
        FULL_HD,
        30,
    ) == (
        (720, 720, 30),
        (480, 480, 30),
        (320, 240, 15),
    )


def test_a_rectangular_source_keeps_the_rectangular_catalogue():
    source = _source(1920, 1080)
    catalogue = catalogue_for_source(CATALOGUE, SQUARE_CATALOGUE, source)
    assert limited_resolutions(
        catalogue,
        source,
        FULL_HD,
        30,
    ) == (
        (1280, 720, 30),
        (1920, 1080, 30),
    )


def test_a_camera_below_every_entry_is_offered_the_smallest_one_alone():
    """HomeKit only negotiates a frame size and shape it knows, so the upscale
    and the pillarboxing are unavoidable — but offering just the smallest entry
    keeps the upscale minimal."""
    assert limited_resolutions(CATALOGUE, _source(896, 512), FULL_HD, 15) == (
        (1280, 720, 15),
    )


def test_a_tiny_camera_is_never_offered_a_frame_it_would_be_blown_up_to():
    assert limited_resolutions(CATALOGUE, _source(640, 480), FULL_HD, 15) == (
        (1280, 720, 15),
    )


def test_an_unprobed_camera_falls_back_to_the_catalogue():
    catalogue = catalogue_for_source(CATALOGUE, SQUARE_CATALOGUE, UNKNOWN)
    assert limited_resolutions(catalogue, UNKNOWN, FULL_HD, 30) == (
        (1280, 720, 30),
        (1920, 1080, 30),
    )


def test_an_unprobed_camera_under_every_entry_still_gets_an_offer():
    assert limited_resolutions(CATALOGUE, UNKNOWN, _limits(640, 480), 30) == (
        (1280, 720, 30),
    )


def test_a_slower_camera_is_below_every_rate_a_hub_takes():
    """A hub stops choosing below 15 fps, so a 10 fps camera has to be raised."""
    from custom_components.homekit_secure_video.offer.recording_offer import (
        RECORDING_FRAME_RATES,
    )

    assert limited_frame_rate(_source(640, 480, 10.0), 30) < min(RECORDING_FRAME_RATES)


def test_an_entry_slower_than_the_frame_rate_keeps_its_own():
    """The Apple Watch entry is 15 fps in the catalogue and must stay so."""
    from custom_components.homekit_secure_video.offer import SUPPORTED_RESOLUTIONS

    offered = limited_resolutions(
        SUPPORTED_RESOLUTIONS, _source(1920, 1080, 30.0), _limits(3840, 2160), 30
    )

    assert (320, 240, 15) in offered
    assert (1920, 1080, 30) in offered
