"""Bitrate modes of the audio of a recording."""

from enum import IntEnum


class HomeKitSecureVideoAudioBitrateMode(IntEnum):
    """Whether the audio bitrate is variable or constant."""

    VARIABLE = 0
    CONSTANT = 1
