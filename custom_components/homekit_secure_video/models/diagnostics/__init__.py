"""What the diagnostics hold."""

from .accessory_diagnostics import HomeKitSecureVideoAccessoryDiagnostics
from .diagnostics_entry import HomeKitSecureVideoDiagnosticsEntry
from .diagnostics_payload import HomeKitSecureVideoDiagnosticsPayload
from .recorder_diagnostics import HomeKitSecureVideoRecorderDiagnostics
from .recording_diagnostics import HomeKitSecureVideoRecordingDiagnostics
from .recording_statistics import HomeKitSecureVideoRecordingStatistics

__all__ = [
    "HomeKitSecureVideoAccessoryDiagnostics",
    "HomeKitSecureVideoDiagnosticsEntry",
    "HomeKitSecureVideoDiagnosticsPayload",
    "HomeKitSecureVideoRecorderDiagnostics",
    "HomeKitSecureVideoRecordingDiagnostics",
    "HomeKitSecureVideoRecordingStatistics",
]
