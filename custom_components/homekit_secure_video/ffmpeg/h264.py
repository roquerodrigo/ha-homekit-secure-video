"""How ffmpeg is told to write H.264."""

from typing import Final

# The encoder has to keep up with a live camera on a Raspberry Pi, so quality
# per bit is traded for speed.
ENCODER: Final = "libx264"
PRESET: Final = "ultrafast"

H264_PROFILE_NAMES: Final = ("baseline", "main", "high")
H264_LEVEL_NAMES: Final = ("3.1", "3.2", "4.0")

MAX_HOMEKIT_H264_LEVEL: Final = 40
DEFAULT_PROFILE: Final = "main"
DEFAULT_LEVEL: Final = "4.0"


def copy_arguments(source_level: int | None) -> list[str]:
    """
    Return the arguments that pass the camera's own H.264 through untouched.

    Only the declared level is rewritten, and only when the camera ships one
    above what HomeKit accepts: the level lives in the stream's SPS, so it can
    be corrected in place without re-encoding.
    """
    if source_level is None or source_level <= MAX_HOMEKIT_H264_LEVEL:
        return ["-c:v", "copy"]
    return ["-c:v", "copy", "-bsf:v", "h264_metadata=level=4"]


def profile_name(profile_id: int | None) -> str:
    """Return the ffmpeg name of a HomeKit H.264 profile."""
    if profile_id is None or profile_id >= len(H264_PROFILE_NAMES):
        return DEFAULT_PROFILE
    return H264_PROFILE_NAMES[profile_id]


def level_name(level_id: int | None) -> str:
    """Return the ffmpeg name of a HomeKit H.264 level."""
    if level_id is None or level_id >= len(H264_LEVEL_NAMES):
        return DEFAULT_LEVEL
    return H264_LEVEL_NAMES[level_id]
