"""What the diagnostics of an entry hold."""

from typing import TYPE_CHECKING, NotRequired, TypedDict

if TYPE_CHECKING:
    from ..stored import HomeKitSecureVideoSourceProfileData
    from .accessory_diagnostics import HomeKitSecureVideoAccessoryDiagnostics
    from .diagnostics_entry import HomeKitSecureVideoDiagnosticsEntry
    from .recording_diagnostics import HomeKitSecureVideoRecordingDiagnostics


class HomeKitSecureVideoDiagnosticsPayload(TypedDict):
    """What the diagnostics of an entry hold; only the entry when it is not loaded."""

    entry: HomeKitSecureVideoDiagnosticsEntry
    accessory: NotRequired[HomeKitSecureVideoAccessoryDiagnostics]
    services: NotRequired[list[str]]
    data_stream_port: NotRequired[int | None]
    camera_source: NotRequired[HomeKitSecureVideoSourceProfileData | None]
    recording: NotRequired[HomeKitSecureVideoRecordingDiagnostics]
