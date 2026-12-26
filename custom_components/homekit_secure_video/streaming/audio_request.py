"""The audio a controller asked for."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoAudioRequest:
    """The audio a controller asked for, and where it wants it."""

    port: int
    srtp_key: str = field(repr=False)
    ssrc: int
    codec: bytes | None = None
    channels: int | None = None
    sample_rate_khz: int | None = None
    packet_milliseconds: int | None = None
    max_bitrate_kbps: int | None = None
    payload_type: int | None = None
