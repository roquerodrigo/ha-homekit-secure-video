"""Diagnostics of the recording side of an accessory."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from .recorder_diagnostics import HomeKitSecureVideoRecorderDiagnostics
    from .recording_statistics import HomeKitSecureVideoRecordingStatistics


class HomeKitSecureVideoRecordingDiagnostics(TypedDict):
    """State of the negotiation and delivery of recordings."""

    enabled: bool
    audio_enabled: bool
    in_flight: bool
    recordings_started: int
    selected_configuration: dict[str, int | str] | None
    last_session: HomeKitSecureVideoRecordingStatistics | None
    recorder: HomeKitSecureVideoRecorderDiagnostics
