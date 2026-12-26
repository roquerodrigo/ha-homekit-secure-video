import pytest

from custom_components.homekit_secure_video.streaming import parse_stream_request
from custom_components.homekit_secure_video.streaming.audio_request import (
    HomeKitSecureVideoAudioRequest,
)
from custom_components.homekit_secure_video.streaming.stream_request import (
    HomeKitSecureVideoStreamRequest,
)
from custom_components.homekit_secure_video.streaming.video_request import (
    HomeKitSecureVideoVideoRequest,
)

from ..requests import AUDIO_REQUEST, STREAM_REQUEST


def test_the_whole_negotiation_is_read():
    request = parse_stream_request(
        AUDIO_REQUEST
        | {
            "width": 1280,
            "height": 720,
            "fps": 30,
            "v_profile_id": b"\x01",
            "v_level": b"\x02",
        }
    )

    assert request == HomeKitSecureVideoStreamRequest(
        address="192.168.1.10",
        video=HomeKitSecureVideoVideoRequest(
            port=50000,
            srtp_key="c3JydHBrZXk=",
            ssrc=12345,
            max_bitrate_kbps=299,
            width=1280,
            height=720,
            frame_rate=30,
            profile=1,
            level=2,
        ),
        audio=HomeKitSecureVideoAudioRequest(
            port=50002,
            srtp_key="YXVkaW9rZXk=",
            ssrc=54321,
            codec=b"\x03",
            channels=1,
            sample_rate_khz=24,
            packet_milliseconds=20,
            max_bitrate_kbps=32,
            payload_type=110,
        ),
    )


@pytest.mark.parametrize("missing", ["a_port", "a_srtp_key", "a_ssrc"])
def test_audio_that_goes_nowhere_was_not_asked_for(missing):
    negotiated = {key: value for key, value in AUDIO_REQUEST.items() if key != missing}

    assert parse_stream_request(negotiated).audio is None


def test_the_keys_never_show_up_in_a_log():
    request = repr(parse_stream_request(AUDIO_REQUEST))

    assert STREAM_REQUEST["v_srtp_key"] not in request
    assert AUDIO_REQUEST["a_srtp_key"] not in request
