"""Diagnostics of the published accessory."""

from typing import TypedDict


class HomeKitSecureVideoAccessoryDiagnostics(TypedDict):
    """Status of the published accessory, without what pairs with it."""

    paired: bool
    streaming: bool
    recording: bool
    camera_mode: str | None
    last_recording: str | None
