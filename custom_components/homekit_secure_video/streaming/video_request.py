"""The video a controller asked for."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoVideoRequest:
    """The video a controller asked for, and where it wants it."""

    port: int
    srtp_key: str = field(repr=False)
    ssrc: int
    max_bitrate_kbps: int
    width: int | None = None
    height: int | None = None
    frame_rate: int | None = None
    profile: int | None = None
    level: int | None = None
