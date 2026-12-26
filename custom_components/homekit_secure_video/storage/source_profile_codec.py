"""Conversion between what a camera sends and how it is stored."""

from typing import TYPE_CHECKING

from ..models import HomeKitSecureVideoSourceProfile

if TYPE_CHECKING:
    from ..models import HomeKitSecureVideoSourceProfileData


def encode_source_profile(
    profile: HomeKitSecureVideoSourceProfile,
) -> HomeKitSecureVideoSourceProfileData:
    """Return the profile as it is stored."""
    return {
        "video_codec": profile.video_codec,
        "video_profile": profile.video_profile,
        "video_level": profile.video_level,
        "width": profile.width,
        "height": profile.height,
        "frame_rate": profile.frame_rate,
        "audio_codec": profile.audio_codec,
        "audio_sample_rate": profile.audio_sample_rate,
    }


def decode_source_profile(
    data: HomeKitSecureVideoSourceProfileData | None,
) -> HomeKitSecureVideoSourceProfile:
    """Return the stored profile, empty when there is none."""
    if data is None:
        return HomeKitSecureVideoSourceProfile()
    return HomeKitSecureVideoSourceProfile(
        video_codec=data.get("video_codec"),
        video_profile=data.get("video_profile"),
        video_level=data.get("video_level"),
        width=data.get("width"),
        height=data.get("height"),
        frame_rate=data.get("frame_rate"),
        audio_codec=data.get("audio_codec"),
        audio_sample_rate=data.get("audio_sample_rate"),
    )
