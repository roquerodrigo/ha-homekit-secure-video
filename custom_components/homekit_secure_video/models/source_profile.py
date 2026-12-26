"""What a camera sends."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoSourceProfile:
    """What a camera sends, as far as it answered; empty when it never did."""

    video_codec: str | None = None
    video_profile: str | None = None
    video_level: int | None = None
    width: int | None = None
    height: int | None = None
    frame_rate: float | None = None
    audio_codec: str | None = None
    audio_sample_rate: int | None = None

    @property
    def is_known(self) -> bool:
        """Return whether the camera answered."""
        return self.video_codec is not None

    @property
    def has_audio(self) -> bool:
        """Return whether the camera sends an audio track."""
        return self.audio_codec is not None
