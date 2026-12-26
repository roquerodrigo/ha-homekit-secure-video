"""HomeKit services HAP-python does not have, or not the way HomeKit needs them."""

from .camera_operating_mode import HomeKitSecureVideoCameraOperatingModeService
from .data_stream_transport import HomeKitSecureVideoDataStreamTransportService
from .protocol_information import build_protocol_information_service
from .recording_management import HomeKitSecureVideoRecordingManagementService
from .stream_management import add_active_to_stream_managements

__all__ = [
    "HomeKitSecureVideoCameraOperatingModeService",
    "HomeKitSecureVideoDataStreamTransportService",
    "HomeKitSecureVideoRecordingManagementService",
    "add_active_to_stream_managements",
    "build_protocol_information_service",
]
