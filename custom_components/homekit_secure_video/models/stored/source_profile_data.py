"""What a camera sends, as it is stored."""

from typing import TypedDict


class HomeKitSecureVideoSourceProfileData(TypedDict):
    """What a camera sends, as it is stored and reported in the diagnostics."""

    video_codec: str | None
    video_profile: str | None
    video_level: int | None
    width: int | None
    height: int | None
    frame_rate: float | None
    audio_codec: str | None
    audio_sample_rate: int | None
