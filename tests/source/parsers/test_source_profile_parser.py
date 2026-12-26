import json

import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.source.parsers import parse_source_profile

VIDEO = {
    "codec_type": "video",
    "codec_name": "h264",
    "profile": "High",
    "level": 51,
    "width": 2560,
    "height": 1440,
    "avg_frame_rate": "20/1",
}
AUDIO = {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000"}
UNKNOWN = HomeKitSecureVideoSourceProfile()


def _parse(*streams):
    return parse_source_profile(json.dumps({"streams": streams}).encode())


def test_both_tracks_are_read():
    assert _parse(VIDEO, AUDIO) == HomeKitSecureVideoSourceProfile(
        video_codec="h264",
        video_profile="High",
        video_level=51,
        width=2560,
        height=1440,
        frame_rate=20.0,
        audio_codec="aac",
        audio_sample_rate=48000,
    )


def test_only_the_first_stream_of_each_kind_counts():
    profile = _parse(VIDEO, VIDEO | {"width": 640}, AUDIO, AUDIO | {"codec_name": "x"})

    assert (profile.width, profile.audio_codec) == (2560, "aac")


def test_a_camera_without_audio_has_none():
    assert not _parse(VIDEO).has_audio


@pytest.mark.parametrize(
    ("rational", "expected"),
    [
        ("30000/1001", 29.97),
        ("0/0", None),
        ("30", None),
        ("fast/1", None),
        (None, None),
    ],
)
def test_the_frame_rate_is_a_number_or_nothing(rational, expected):
    assert _parse(VIDEO | {"avg_frame_rate": rational}).frame_rate == expected


def test_a_field_of_the_wrong_type_is_missing():
    profile = _parse(
        VIDEO | {"level": "N/A", "width": None, "height": 0},
        AUDIO | {"sample_rate": "N/A"},
    )

    assert profile.video_codec == "h264"
    assert (profile.video_level, profile.width, profile.height) == (None, None, None)
    assert (profile.audio_codec, profile.audio_sample_rate) == ("aac", None)


@pytest.mark.parametrize(
    "answer",
    [b"", b"not json", b"[]", b"{}", b'{"streams": 3}', b'{"streams": ["x", null]}'],
)
def test_an_unreadable_answer_is_an_unknown_camera(answer):
    assert parse_source_profile(answer) == UNKNOWN
