"""HomeKit camera accessory backed by a Home Assistant camera entity."""

import asyncio
from typing import TYPE_CHECKING, Final, cast

from homeassistant.components import camera
from pyhap import tlv
from pyhap.camera import STREAMING_STATUS, Camera
from pyhap.const import CATEGORY_CAMERA

from ..const import DEFAULT_REENCODE, DEFAULT_STREAM_AUDIO, MANUFACTURER, MODEL
from ..offer import build_live_offer, build_recording_offer, read_offer_limits
from ..source import log_unusable_source
from ..streaming import HomeKitSecureVideoLiveViews, parse_stream_request
from .camera_recording import HomeKitSecureVideoCameraRecording
from .firmware_revision import firmware_revision
from .hap_services import (
    HomeKitSecureVideoDataStreamTransportService,
    add_active_to_stream_managements,
    build_protocol_information_service,
)
from .triggers import HomeKitSecureVideoDoorbellTrigger, HomeKitSecureVideoMotionTrigger

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine

    from homeassistant.core import HomeAssistant
    from pyhap.service import Service

    from ..datastream import HomeKitSecureVideoDataStreamServer
    from ..models import (
        HomeKitSecureVideoConfigData,
        HomeKitSecureVideoConfigEntry,
        HomeKitSecureVideoOptionsData,
        HomeKitSecureVideoRecordingState,
    )
    from ..source import HomeKitSecureVideoCameraSource
    from ..streaming import (
        HomeKitSecureVideoNegotiatedStream,
        HomeKitSecureVideoStreamSessionInfo,
    )
    from .driver import HomeKitSecureVideoAccessoryDriver

LIVE_VIEW_SLOT: Final = "CameraRTPStreamManagement"
STREAMING_AVAILABLE: Final = tlv.encode(
    b"\x01", STREAMING_STATUS["AVAILABLE"], to_base64=True
)


class HomeKitSecureVideoCameraAccessory(Camera):
    """
    HomeKit camera accessory backed by a Home Assistant camera entity.

    HAP-python numbers the services and characteristics in the order they are
    added, and a paired HomeKit knows them by that number: nothing here may be
    reordered, and a new service goes last.
    """

    category: int = CATEGORY_CAMERA

    def __init__(  # noqa: PLR0913 -- one dependency per collaborator
        self,
        driver: HomeKitSecureVideoAccessoryDriver,
        hass: HomeAssistant,
        entry: HomeKitSecureVideoConfigEntry,
        source: HomeKitSecureVideoCameraSource,
        data_stream_server: HomeKitSecureVideoDataStreamServer,
        *,
        stream_address: str,
        version: str,
    ) -> None:
        """Publish the services of one camera."""
        config = cast("HomeKitSecureVideoConfigData", entry.data)
        options = cast("HomeKitSecureVideoOptionsData", entry.options)
        limits = read_offer_limits(options)
        reencode = options.get("reencode", DEFAULT_REENCODE)

        def create_task(
            coroutine: Coroutine[None, None, None], name: str
        ) -> asyncio.Task[None]:
            """Run work Home Assistant must not wait for, owned by the entry."""
            return entry.async_create_background_task(
                hass, coroutine, f"{name} of {source.entity_id}"
            )

        self._hass = hass
        self._source = source
        self._status_changed: Callable[[], None] | None = None
        self._recording_state_changed: Callable[[], None] | None = None
        self._recorder_health_changed: Callable[[], None] | None = None
        self._live_views = HomeKitSecureVideoLiveViews(
            source,
            reencode=reencode,
            with_audio=options.get("stream_audio", DEFAULT_STREAM_AUDIO),
            create_task=create_task,
            changed=self._notify_status_changed,
            slot_freed=self.set_streaming_available,
        )
        self.recording = HomeKitSecureVideoCameraRecording(
            source,
            build_recording_offer(source.profile, limits),
            data_stream_server,
            reencode=reencode,
            create_task=create_task,
            changed=self._handle_recording_changed,
            health_changed=self._notify_recorder_health_changed,
        )

        super().__init__(
            build_live_offer(source.profile, limits, stream_address),
            driver,
            entry.title,
        )
        self.add_service(build_protocol_information_service())
        add_active_to_stream_managements(self)
        self.set_info_service(
            firmware_revision=firmware_revision(version),
            manufacturer=MANUFACTURER,
            model=MODEL,
            serial_number=source.entity_id,
        )
        self._motion = self._add_motion(
            config.get("motion_entity_id"),
            always_on=config.get("always_on_motion", False),
        )
        transport = HomeKitSecureVideoDataStreamTransportService(
            data_stream_server, driver.derive_session_key
        )
        self.add_service(transport.service)
        self.add_service(self.recording.operating_mode.service)
        management = self.recording.management.service
        self.add_service(management)
        management.add_linked_service(transport.service)
        if self._motion is not None:
            management.add_linked_service(self._motion.service)
            self._motion.set_active(active=True)
        self._doorbell = self._add_doorbell(config.get("doorbell_entity_id"))
        log_unusable_source(source, reencode=reencode)

    @property
    def is_streaming(self) -> bool:
        """Return whether at least one live stream session is running."""
        return self._live_views.is_any_running

    def set_recorder_health_callback(self, callback: Callable[[], None]) -> None:
        """Register the callback fired when the recorder stops keeping up."""
        self._recorder_health_changed = callback

    def set_status_changed_callback(self, callback: Callable[[], None]) -> None:
        """Register the callback fired whenever the streaming state changes."""
        self._status_changed = callback

    def set_recording_state_changed_callback(
        self, callback: Callable[[], None]
    ) -> None:
        """Register the callback fired whenever HomeKit changes what it negotiated."""
        self._recording_state_changed = callback

    def restore_recording_state(self, state: HomeKitSecureVideoRecordingState) -> None:
        """Take back what HomeKit negotiated with the previous run."""
        self.recording.restore(state)
        self._mirror_camera_active()

    def setup_message(self) -> None:
        """Keep HAP-python from printing the pairing code to the output."""

    async def run(self) -> None:
        """Start reporting motion and doorbell events from linked entities."""
        if self._motion is not None:
            self._motion.start()
        if self._doorbell is not None:
            self._doorbell.start()
        await super().run()

    async def stop(self) -> None:
        """
        Stop following the sensors, and end every ffmpeg process.

        HAP-python calls this too, once the manager already did.
        """
        for trigger in (self._motion, self._doorbell):
            if trigger is not None:
                trigger.stop()
        await asyncio.gather(self._live_views.async_stop(), self.recording.async_stop())
        await super().stop()

    async def async_get_snapshot(self, image_size: dict[str, int]) -> bytes:
        """Return a JPEG snapshot of the camera at the requested size."""
        image = await camera.async_get_image(
            self._hass,
            self._source.entity_id,
            width=image_size.get("image-width"),
            height=image_size.get("image-height"),
        )
        return image.content

    async def start_stream(
        self,
        session_info: HomeKitSecureVideoStreamSessionInfo,
        stream_config: HomeKitSecureVideoNegotiatedStream,
    ) -> bool:
        """Start pushing the camera stream to the requesting controller."""
        return await self._live_views.async_open(
            session_info, parse_stream_request(stream_config)
        )

    async def stop_stream(
        self, session_info: HomeKitSecureVideoStreamSessionInfo
    ) -> None:
        """Stop the stream belonging to the given session."""
        await self._live_views.async_close(session_info)

    async def reconfigure_stream(
        self,
        session_info: HomeKitSecureVideoStreamSessionInfo,  # noqa: ARG002
        stream_config: HomeKitSecureVideoNegotiatedStream,  # noqa: ARG002
    ) -> bool:
        """Accept the reconfiguration without restarting ffmpeg."""
        return True

    def set_streaming_available(self, stream_idx: int) -> None:
        """
        Tell the controllers that a live view slot is free.

        HAP-python sends the value of the last read, which may well date from
        when the slot was taken.
        """
        slot = self._live_view_slots[stream_idx]
        slot.get_characteristic("StreamingStatus").value = STREAMING_AVAILABLE
        super().set_streaming_available(stream_idx)

    def _add_motion(
        self, entity_id: str | None, *, always_on: bool
    ) -> HomeKitSecureVideoMotionTrigger | None:
        """Publish a motion sensor when something is there to trigger it."""
        if not entity_id and not always_on:
            return None
        return HomeKitSecureVideoMotionTrigger(
            self._hass,
            self.add_preload_service("MotionSensor", chars=["StatusActive"]),
            None if always_on else entity_id,
        )

    def _add_doorbell(
        self, entity_id: str | None
    ) -> HomeKitSecureVideoDoorbellTrigger | None:
        """
        Publish a doorbell when a sensor is linked to it.

        Added after every other service, so linking a doorbell later shifts none of
        the ids a paired hub already knows.
        """
        if not entity_id:
            return None
        return HomeKitSecureVideoDoorbellTrigger(
            self._hass, self.add_preload_service("Doorbell"), entity_id
        )

    @property
    def _live_view_slots(self) -> tuple[Service, ...]:
        """Return the service of each live view slot."""
        return tuple(
            service
            for service in self.services
            if service.display_name == LIVE_VIEW_SLOT
        )

    def _handle_recording_changed(self) -> None:
        """Follow whatever HomeKit wrote, or a recording that started or ended."""
        self._mirror_camera_active()
        if self._recording_state_changed is not None:
            self._recording_state_changed()
        self._notify_status_changed()

    def _mirror_camera_active(self) -> None:
        """Tell the motion sensor whether HomeKit has the camera switched on."""
        if self._motion is not None:
            self._motion.set_active(
                active=self.recording.operating_mode.is_camera_active
            )

    def _notify_status_changed(self) -> None:
        """Tell the manager that the streaming state changed."""
        if self._status_changed is not None:
            self._status_changed()

    def _notify_recorder_health_changed(self) -> None:
        """Tell the manager that the recorder broke down, or recovered."""
        if self._recorder_health_changed is not None:
            self._recorder_health_changed()
