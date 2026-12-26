"""The stream parameters as HAP-python hands them over."""

from typing import NotRequired, TypedDict


class HomeKitSecureVideoNegotiatedStream(TypedDict):
    """
    The stream parameters as HAP-python hands them over.

    Only the ones this integration reads; HAP-python passes a permissive ``dict``.
    """

    address: str
    v_port: int
    v_srtp_key: str
    v_ssrc: int
    v_max_bitrate: int
    width: NotRequired[int]
    height: NotRequired[int]
    fps: NotRequired[int]
    v_profile_id: NotRequired[bytes]
    v_level: NotRequired[bytes]
    a_port: NotRequired[int]
    a_srtp_key: NotRequired[str]
    a_ssrc: NotRequired[int]
    a_codec: NotRequired[bytes]
    a_channel: NotRequired[int]
    a_sample_rate: NotRequired[int]
    a_packet_time: NotRequired[int]
    a_max_bitrate: NotRequired[int]
    a_payload_type: NotRequired[bytes]
