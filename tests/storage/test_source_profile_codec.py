from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.storage import (
    decode_source_profile,
    encode_source_profile,
)

from ..conftest import SOURCE_PROFILE


def test_a_profile_is_stored_field_by_field():
    stored = encode_source_profile(SOURCE_PROFILE)

    assert stored == {
        "video_codec": "h264",
        "video_profile": "High",
        "video_level": 40,
        "width": 1920,
        "height": 1080,
        "frame_rate": 30.0,
        "audio_codec": None,
        "audio_sample_rate": None,
    }
    assert decode_source_profile(stored) == SOURCE_PROFILE


def test_what_is_not_there_is_unknown():
    assert decode_source_profile(None) == HomeKitSecureVideoSourceProfile()
    assert decode_source_profile({"width": 640, "later": 1}) == (
        HomeKitSecureVideoSourceProfile(width=640)
    )
