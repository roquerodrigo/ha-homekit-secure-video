"""Containers a recording is delivered in."""

from enum import IntEnum


class HomeKitSecureVideoMediaContainerType(IntEnum):
    """Container a recording is delivered in."""

    FRAGMENTED_MP4 = 0x00
