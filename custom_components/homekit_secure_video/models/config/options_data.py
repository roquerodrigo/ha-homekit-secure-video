"""Typed shape of the options of the entry."""

from typing import NotRequired, TypedDict


class HomeKitSecureVideoOptionsData(TypedDict, total=False):
    """Shape of the options of the entry."""

    max_width: NotRequired[int]
    max_height: NotRequired[int]
    max_fps: NotRequired[int]
    reencode: NotRequired[bool]
    stream_audio: NotRequired[bool]
