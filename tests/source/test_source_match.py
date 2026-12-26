import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.recording.configuration import (
    parse_selected_configuration,
)
from custom_components.homekit_secure_video.source import source_matches_configuration

from ..builders import selected_tlv


def _selected_configuration():
    return parse_selected_configuration(selected_tlv())


def _profile(**overrides):
    return HomeKitSecureVideoSourceProfile(
        **{
            "video_codec": "h264",
            "width": 1920,
            "height": 1080,
            "frame_rate": 30.0,
            **overrides,
        }
    )


def test_an_exact_match_may_be_copied():
    assert source_matches_configuration(_profile(), _selected_configuration())


def test_a_faster_source_may_be_copied():
    assert source_matches_configuration(
        _profile(frame_rate=60.0), _selected_configuration()
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"video_codec": "hevc"},
        {"width": 896},
        {"height": 512},
        {"frame_rate": 20.0},
        {"frame_rate": None},
    ],
)
def test_anything_else_must_be_re_encoded(overrides):
    assert not source_matches_configuration(
        _profile(**overrides), _selected_configuration()
    )
