import logging
from unittest.mock import MagicMock

import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.source import log_unusable_source


@pytest.mark.parametrize(
    ("profile", "reencode", "level", "expected"),
    [
        ({"width": 2880, "height": 1616}, True, "INFO", "it is scaled down"),
        ({"width": 2880, "height": 1616}, False, "WARNING", "did not ask for"),
        ({"video_codec": "hevc"}, True, "INFO", "it is re-encoded to the H.264"),
        ({"video_codec": "hevc"}, False, "WARNING", "only plays H.264"),
        ({"video_level": 41}, True, "INFO", "level 4.1, above the 4.0"),
        ({"video_level": 41}, False, "INFO", "its level rewritten"),
    ],
)
def test_what_homekit_cannot_take_is_logged(caplog, profile, reencode, level, expected):
    caplog.set_level(logging.INFO)
    source = MagicMock(
        entity_id="camera.porch", profile=HomeKitSecureVideoSourceProfile(**profile)
    )

    log_unusable_source(source, reencode=reencode)

    [record] = caplog.records
    assert record.levelname == level
    assert "camera.porch" in record.message
    assert expected in record.message


@pytest.mark.parametrize("reencode", [True, False])
def test_a_camera_homekit_can_take_is_not_logged(caplog, reencode):
    caplog.set_level(logging.INFO)
    profile = HomeKitSecureVideoSourceProfile(
        video_codec="h264", video_level=40, width=1920, height=1080
    )

    log_unusable_source(MagicMock(profile=profile), reencode=reencode)

    assert caplog.records == []
