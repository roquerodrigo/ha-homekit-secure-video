"""Reads the stream parameters HAP-python hands over."""

from typing import TYPE_CHECKING

from ..audio_request import HomeKitSecureVideoAudioRequest
from ..stream_request import HomeKitSecureVideoStreamRequest
from ..video_request import HomeKitSecureVideoVideoRequest

if TYPE_CHECKING:
    from ..negotiated_stream import HomeKitSecureVideoNegotiatedStream


def parse_stream_request(
    negotiated: HomeKitSecureVideoNegotiatedStream,
) -> HomeKitSecureVideoStreamRequest:
    """Return what the controller asked for, without audio when it asked for none."""
    return HomeKitSecureVideoStreamRequest(
        address=negotiated["address"],
        video=HomeKitSecureVideoVideoRequest(
            port=negotiated["v_port"],
            srtp_key=negotiated["v_srtp_key"],
            ssrc=negotiated["v_ssrc"],
            max_bitrate_kbps=negotiated["v_max_bitrate"],
            width=negotiated.get("width"),
            height=negotiated.get("height"),
            frame_rate=negotiated.get("fps"),
            profile=_first_byte(negotiated.get("v_profile_id")),
            level=_first_byte(negotiated.get("v_level")),
        ),
        audio=_parse_audio(negotiated),
    )


def _parse_audio(
    negotiated: HomeKitSecureVideoNegotiatedStream,
) -> HomeKitSecureVideoAudioRequest | None:
    port = negotiated.get("a_port")
    srtp_key = negotiated.get("a_srtp_key")
    ssrc = negotiated.get("a_ssrc")
    if port is None or srtp_key is None or ssrc is None:
        return None
    return HomeKitSecureVideoAudioRequest(
        port=port,
        srtp_key=srtp_key,
        ssrc=ssrc,
        codec=negotiated.get("a_codec"),
        channels=negotiated.get("a_channel"),
        sample_rate_khz=negotiated.get("a_sample_rate"),
        packet_milliseconds=negotiated.get("a_packet_time"),
        max_bitrate_kbps=negotiated.get("a_max_bitrate"),
        payload_type=_first_byte(negotiated.get("a_payload_type")),
    )


def _first_byte(value: bytes | None) -> int | None:
    """Return the number HAP carries in a single byte."""
    return value[0] if value else None
