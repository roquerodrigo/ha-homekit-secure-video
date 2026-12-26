"""The codecs this accessory can produce."""

from typing import Final

from pyhap.camera import (
    VIDEO_CODEC_PARAM_LEVEL_TYPES,
    VIDEO_CODEC_PARAM_PROFILE_ID_TYPES,
)

# HomeKit prefers the highest profile offered; Scrypted advertises only Main
# for streaming, and re-encoding makes that a promise this accessory can keep.
VIDEO_PROFILES: Final[tuple[bytes, ...]] = (VIDEO_CODEC_PARAM_PROFILE_ID_TYPES["MAIN"],)
VIDEO_LEVELS: Final[tuple[bytes, ...]] = (
    VIDEO_CODEC_PARAM_LEVEL_TYPES["TYPE3_1"],
    VIDEO_CODEC_PARAM_LEVEL_TYPES["TYPE3_2"],
    VIDEO_CODEC_PARAM_LEVEL_TYPES["TYPE4_0"],
)
