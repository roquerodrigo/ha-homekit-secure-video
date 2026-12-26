"""Audio codecs of a recording."""

from enum import IntEnum


class HomeKitSecureVideoRecordingAudioCodec(IntEnum):
    """Audio codec of a recording."""

    AAC_LC = 0
    AAC_ELD = 1
