"""Diagnostics of the ffmpeg process feeding the recordings."""

from typing import TypedDict


class HomeKitSecureVideoRecorderDiagnostics(TypedDict):
    """State of the ffmpeg process feeding the recordings."""

    running: bool
    has_initialization_segment: bool
    prebuffer_capacity: int
    prebuffered_fragments: int
    prebuffered_bytes: int
