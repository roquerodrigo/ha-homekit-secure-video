"""The recording side of a camera accessory."""

from dataclasses import fields
from enum import IntEnum
from typing import TYPE_CHECKING

from ..const import LOGGER
from ..recording.configuration import encode_offer
from ..recording.delivery import HomeKitSecureVideoRecordingDeliveries
from ..recording.encoding import (
    HomeKitSecureVideoRecorder,
    HomeKitSecureVideoRecorderSupervisor,
    HomeKitSecureVideoRecordingDemand,
)
from ..storage import encode_source_profile
from .hap_services import (
    HomeKitSecureVideoCameraOperatingModeService,
    HomeKitSecureVideoRecordingManagementService,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from ..datastream import HomeKitSecureVideoDataStreamServer
    from ..ffmpeg import TaskFactory
    from ..models import (
        HomeKitSecureVideoRecordingDiagnostics,
        HomeKitSecureVideoRecordingState,
    )
    from ..recording.configuration import (
        HomeKitSecureVideoSelectedConfiguration,
        HomeKitSecureVideoSupportedConfiguration,
    )
    from ..source import HomeKitSecureVideoCameraSource


def _readable(value: object) -> int | str:
    """Render one negotiated field for the diagnostics dump."""
    if isinstance(value, IntEnum):
        return value.name
    return value if isinstance(value, int) else str(value)


def _describe(
    selected: HomeKitSecureVideoSelectedConfiguration | None,
) -> dict[str, int | str] | None:
    """Return the negotiated configuration, field by field."""
    if selected is None:
        return None
    return {
        field.name: _readable(getattr(selected, field.name))
        for field in fields(selected)
    }


class HomeKitSecureVideoCameraRecording:
    """
    What HomeKit wants recorded, the recorder that follows it and the deliveries.

    It ties together the two services HomeKit writes to, the recorder and the
    recordings the hub asks for.
    """

    def __init__(  # noqa: PLR0913 -- one dependency per collaborator
        self,
        source: HomeKitSecureVideoCameraSource,
        supported: HomeKitSecureVideoSupportedConfiguration,
        data_stream_server: HomeKitSecureVideoDataStreamServer,
        *,
        reencode: bool,
        create_task: TaskFactory,
        changed: Callable[[], None],
        health_changed: Callable[[], None],
    ) -> None:
        """Take the camera to record, what to offer and who to tell about changes."""
        self._source = source
        self._changed = changed
        self.operating_mode = HomeKitSecureVideoCameraOperatingModeService(
            self._handle_change
        )
        self.management = HomeKitSecureVideoRecordingManagementService(
            encode_offer(supported), self._handle_change
        )
        self._recorder = HomeKitSecureVideoRecorder(source.ffmpeg_binary, create_task)
        self._supervisor = HomeKitSecureVideoRecorderSupervisor(
            self._recorder,
            source,
            self._demand,
            reencode=reencode,
            create_task=create_task,
            health_changed=health_changed,
        )
        self._deliveries = HomeKitSecureVideoRecordingDeliveries(
            data_stream_server,
            self._recorder,
            is_allowed=lambda: self._is_allowed,
            is_configured=lambda: self.management.selected_configuration is not None,
            create_task=create_task,
            changed=self._handle_change,
        )

    @property
    def camera_mode(self) -> str:
        """Return the mode HomeKit put this camera in."""
        if not self.operating_mode.is_camera_active:
            return "off"
        if self.management.is_recording_enabled:
            return "stream_and_record"
        if self.operating_mode.are_event_snapshots_active:
            return "detect_activity"
        return "stream"

    @property
    def is_in_flight(self) -> bool:
        """Return whether a recording is being delivered right now."""
        return self._deliveries.is_in_flight

    @property
    def last_recording(self) -> datetime | None:
        """Return when the last recording finished being delivered."""
        return self._deliveries.last_recording

    @property
    def is_recorder_unhealthy(self) -> bool:
        """Return whether the recorder keeps failing to stay up."""
        return self._supervisor.is_unhealthy

    @property
    def diagnostics(self) -> HomeKitSecureVideoRecordingDiagnostics:
        """Report what HomeKit negotiated and what has been delivered."""
        return {
            "enabled": self.management.is_recording_enabled,
            "audio_enabled": self.management.is_audio_enabled,
            "in_flight": self._deliveries.is_in_flight,
            "recordings_started": self._deliveries.started,
            "selected_configuration": _describe(self.management.selected_configuration),
            "last_session": self._deliveries.last_statistics,
            "recorder": self._recorder.diagnostics,
        }

    @property
    def state(self) -> HomeKitSecureVideoRecordingState:
        """Return what HomeKit negotiated, in the shape kept across restarts."""
        return {
            "supported_configuration_fingerprint": (
                self.management.supported_configuration_fingerprint
            ),
            "selected_configuration": self.management.selected_configuration_value,
            "recording_active": self.management.is_recording_enabled,
            "recording_audio_active": self.management.is_audio_enabled,
            "event_snapshots_active": self.operating_mode.are_event_snapshots_active,
            "homekit_camera_active": self.operating_mode.is_camera_active,
            "periodic_snapshots_active": (
                self.operating_mode.are_periodic_snapshots_active
            ),
            "source_profile": encode_source_profile(self._source.profile),
        }

    def restore(self, state: HomeKitSecureVideoRecordingState) -> None:
        """
        Take back what HomeKit negotiated with the previous run.

        The hub does not negotiate again on every connection, so the accessory
        has to come back exactly as the hub left it — recording on, and the
        recorder already running, when that is what it had asked for.
        """
        self.management.restore(state)
        self.operating_mode.restore(
            event_snapshots_active=state["event_snapshots_active"],
            homekit_camera_active=state["homekit_camera_active"],
            periodic_snapshots_active=state["periodic_snapshots_active"],
        )
        self._supervisor.request_sync()

    async def async_stop(self) -> None:
        """
        Stop recording for good.

        The recording in flight goes first, while the accessory is still
        coherent: a delivery left running reaches back into it as it closes.
        """
        await self._deliveries.async_stop()
        await self._supervisor.async_stop()

    @property
    def _is_allowed(self) -> bool:
        """Return whether HomeKit lets this camera record."""
        return (
            self.management.is_recording_enabled
            and self.operating_mode.is_camera_active
        )

    def _demand(self) -> HomeKitSecureVideoRecordingDemand | None:
        """Return what the recorder has to encode, or None to keep it off."""
        configuration = self.management.selected_configuration
        if not self._is_allowed or configuration is None:
            return None
        return HomeKitSecureVideoRecordingDemand(
            configuration, with_audio=self.management.is_audio_enabled
        )

    def _handle_change(self) -> None:
        """
        Follow whatever HomeKit wrote, or a recording that started or ended.

        This runs inside the write of a controller and inside the data stream, so a
        listener that fails must not reach either of them.
        """
        if not self._is_allowed:
            self._deliveries.abort()
        self._supervisor.request_sync()
        try:
            self._changed()
        except Exception:  # noqa: BLE001 -- see above
            LOGGER.exception("Failed to report a change of the camera")
