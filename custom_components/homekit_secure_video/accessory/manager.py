"""Lifecycle of the HomeKit accessory published for one config entry."""

import asyncio
from typing import TYPE_CHECKING, Final, cast

from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.components.network import async_get_source_ip
from homeassistant.components.zeroconf import async_get_async_zeroconf
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError

from ..const import DOMAIN, LOGGER
from ..datastream import HomeKitSecureVideoDataStreamServer
from ..ffmpeg import PROCESS_END_SECONDS, describe_error
from ..issues import (
    async_clear_issues,
    async_review_camera_source,
    async_review_recorder_health,
)
from ..models import (
    HomeKitSecureVideoAccessoryStatus,
    HomeKitSecureVideoSourceProfile,
)
from ..source import HomeKitSecureVideoCameraSource
from ..storage import (
    HomeKitSecureVideoRecordingStateStore,
    async_remove_pairing_file,
    decode_source_profile,
    pairing_file,
)
from .camera_accessory import HomeKitSecureVideoCameraAccessory
from .driver import HomeKitSecureVideoAccessoryDriver

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine

    from homeassistant.core import HomeAssistant
    from zeroconf.asyncio import AsyncZeroconf

    from ..models import (
        HomeKitSecureVideoConfigData,
        HomeKitSecureVideoConfigEntry,
        HomeKitSecureVideoRecordingDiagnostics,
    )

# The accessory ends its processes in at most two steps that wait for one each:
# the attempt it calls off, and the recorder. The limit has to be longer, or it
# would interrupt the very cleanup it waits for.
ACCESSORY_STOP_SECONDS: Final = 3 * PROCESS_END_SECONDS
STOP_SECONDS: Final = 10


def _close_hap_server(driver: HomeKitSecureVideoAccessoryDriver) -> None:
    """Release the HAP socket, if the driver got as far as opening it."""
    if driver.http_server.server is not None:
        driver.http_server.async_stop()


async def _bounded(
    what: str, step: Coroutine[None, None, None], limit: float = STOP_SECONDS
) -> bool:
    """Await one shutdown step, giving up rather than hanging the unload."""
    LOGGER.debug("Stopping the %s", what)
    try:
        async with asyncio.timeout(limit):
            await step
    except TimeoutError:
        LOGGER.warning("Timed out stopping the %s; carrying on", what)
    except Exception:  # noqa: BLE001 -- a failed step must not block the rest
        LOGGER.exception("Failed to stop the %s; carrying on", what)
    else:
        return True
    return False


class HomeKitSecureVideoAccessoryManager:
    """
    Lifecycle of the HomeKit accessory published for one config entry.

    One lock covers publishing, withdrawing and resetting the pairing: two
    accessories of the same entry would share a port and an identity.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: HomeKitSecureVideoConfigEntry,
        version: str,
    ) -> None:
        """Initialize the manager for one config entry."""
        self._hass = hass
        self._entry = entry
        self._version = version
        self._lock = asyncio.Lock()
        self._released = False
        self._publishing: asyncio.Timeout | None = None
        self._final_status: HomeKitSecureVideoAccessoryStatus | None = None
        self._driver: HomeKitSecureVideoAccessoryDriver | None = None
        self._driver_started = False
        self._accessory: HomeKitSecureVideoCameraAccessory | None = None
        self._source: HomeKitSecureVideoCameraSource | None = None
        self._data_stream_server = HomeKitSecureVideoDataStreamServer()
        self._recording_state_store = HomeKitSecureVideoRecordingStateStore(
            hass, entry.entry_id
        )
        self._status_listeners: list[Callable[[], None]] = []

    @property
    def status(self) -> HomeKitSecureVideoAccessoryStatus:
        """Return the current status, or the last one while Home Assistant stops."""
        if self._final_status is not None:
            return self._final_status
        driver = self._driver
        accessory = self._accessory
        if driver is None or accessory is None:
            return HomeKitSecureVideoAccessoryStatus()
        pincode: bytes = driver.state.pincode
        return HomeKitSecureVideoAccessoryStatus(
            pairing_code=pincode.decode(),
            setup_uri=accessory.xhm_uri(),
            paired=bool(driver.state.paired),
            streaming=accessory.is_streaming,
            recording=accessory.recording.is_in_flight,
            camera_mode=accessory.recording.camera_mode,
            last_recording=accessory.recording.last_recording,
        )

    @property
    def recording_diagnostics(self) -> HomeKitSecureVideoRecordingDiagnostics | None:
        """Report the recording state of the accessory, for diagnostics."""
        return self._accessory.recording.diagnostics if self._accessory else None

    @property
    def published_services(self) -> tuple[str, ...]:
        """Return the HAP services the accessory currently publishes."""
        if self._accessory is None:
            return ()
        return tuple(
            sorted(service.display_name for service in self._accessory.services)
        )

    @property
    def data_stream_port(self) -> int | None:
        """Return the port the data stream server listens on."""
        return self._data_stream_server.port

    async def async_probe_camera(self) -> HomeKitSecureVideoSourceProfile:
        """Report what the camera sends right now, for diagnostics."""
        if self._source is None:
            return HomeKitSecureVideoSourceProfile()
        return await self._source.async_probe()

    def async_add_status_listener(
        self, listener: Callable[[], None]
    ) -> Callable[[], None]:
        """Register a listener fired whenever the accessory status changes."""
        self._status_listeners.append(listener)

        def unsubscribe() -> None:
            self._status_listeners.remove(listener)

        return unsubscribe

    async def async_start(self) -> None:
        """Publish the accessory and start advertising it over mDNS."""
        async with self._lock:
            await self._async_publish()

    async def async_stop(self) -> None:
        """
        Withdraw the accessory for good, and release its resources.

        The listeners are told too, so the entities never keep showing a published
        accessory that is gone.
        """
        self._released = True
        async with self._lock:
            await self._async_withdraw()
        async_clear_issues(self._hass, self._entry.entry_id)
        self._notify_status_listeners()

    async def async_shut_down(self) -> None:
        """
        Withdraw the accessory because Home Assistant is stopping.

        Nobody is told: the accessory is still paired and comes back with the next
        start, and the states and issues of the entry are kept until then. An
        accessory that is still being published is called off, since nobody waits
        for it any more.
        """
        self._final_status = self.status
        self._released = True
        if self._publishing is not None:
            self._publishing.reschedule(self._hass.loop.time())
        async with self._lock:
            await self._async_withdraw()

    async def async_reset_pairing(self) -> None:
        """
        Drop every pairing and publish the accessory again, ready to pair.

        The pairing code stays: it is pinned on the config entry, so the code
        and QR code shown as entities remain the ones to pair with. A start
        that fails here is handed to Home Assistant's own retry, since the
        entry stays loaded and nothing else would bring the camera back.
        """
        async with self._lock:
            if not self._is_loaded():
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="entry_not_loaded"
                )
            await self._async_withdraw()
            async_review_recorder_health(self._hass, self._entry, failing=False)
            self._notify_status_listeners()
            await async_remove_pairing_file(self._hass, self._entry.entry_id)
            await self._recording_state_store.async_remove()
            if not self._is_loaded():
                # The entry is being unloaded, which waits for this to end.
                return
            try:
                await self._async_publish()
            except Exception as exception:
                if self._is_loaded():
                    self._hass.config_entries.async_schedule_reload(
                        self._entry.entry_id
                    )
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="reset_pairing_failed",
                    translation_placeholders={"error": describe_error(exception)},
                ) from exception

    def _is_loaded(self) -> bool:
        """Return whether the entry still wants this accessory."""
        return not self._released and self._entry.state is ConfigEntryState.LOADED

    async def _async_publish(self) -> None:
        """
        Publish the accessory, releasing what was acquired when a step fails.

        The data stream server holds a listening socket and the driver holds the
        reserved HAP port, and a retried setup that leaves them behind runs out
        of both.
        """
        try:
            # Without a limit of its own: it is there for the stop to bring forward.
            async with asyncio.timeout(None) as self._publishing:
                await self._async_build_and_start()
        except BaseException:
            self._publishing = None
            await self._async_withdraw()
            raise
        self._publishing = None

    async def _async_build_and_start(self) -> None:
        """Build the driver and the accessory, and start them."""
        config = cast("HomeKitSecureVideoConfigData", self._entry.data)
        source_ip = await async_get_source_ip(self._hass)
        async_zeroconf = async_get_async_zeroconf(self._hass)
        driver = await self._hass.async_add_executor_job(
            self._create_driver, source_ip, config, async_zeroconf
        )
        driver.state.setup_id = config["setup_id"]
        await self._data_stream_server.async_start(source_ip)
        recording_state = await self._recording_state_store.async_load()
        source = HomeKitSecureVideoCameraSource(
            self._hass,
            get_ffmpeg_manager(self._hass).binary,
            config["camera_entity_id"],
            decode_source_profile(
                recording_state["source_profile"] if recording_state else None
            ),
        )
        await self._async_identify(source)
        accessory = HomeKitSecureVideoCameraAccessory(
            driver,
            self._hass,
            self._entry,
            source,
            self._data_stream_server,
            stream_address=source_ip,
            version=self._version,
        )
        # Kept from this point so a start that fails further down still stops
        # it: restoring the recording state below already starts its recorder.
        self._accessory = accessory
        self._driver = driver
        self._source = source
        accessory.set_status_changed_callback(self._notify_status_listeners)
        accessory.set_recorder_health_callback(self._report_recorder_health)
        accessory.set_recording_state_changed_callback(
            lambda: self._recording_state_store.save(accessory.recording.state)
        )
        if recording_state is not None:
            accessory.restore_recording_state(recording_state)

        await self._hass.async_add_executor_job(driver.add_accessory, accessory)
        await driver.async_start()
        self._driver_started = True
        LOGGER.debug("Published %s on port %s", self._entry.title, config["port"])
        self._notify_status_listeners()

    async def _async_identify(self, source: HomeKitSecureVideoCameraSource) -> None:
        """
        Ask the camera what it sends, which decides what HomeKit is offered.

        On a Home Assistant restart this can run before the integration owning
        the camera has set it up. That is not a broken configuration, just a
        race, so it is reported as "not ready" and Home Assistant retries.
        """
        try:
            has_stream_source = await source.async_identify()
        except HomeAssistantError as exception:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key=exception.translation_key,
                translation_placeholders=exception.translation_placeholders,
            ) from exception
        async_review_camera_source(
            self._hass, self._entry, source.profile, has_stream_source=has_stream_source
        )

    def _report_recorder_health(self) -> None:
        """Turn the accessory losing its recorder into a repair issue."""
        if self._accessory is not None:
            async_review_recorder_health(
                self._hass,
                self._entry,
                failing=self._accessory.recording.is_recorder_unhealthy,
            )

    async def _async_withdraw(self) -> None:
        """
        Stop advertising the accessory and release its resources.

        Every step is bounded: an unload that hangs leaves the config entry
        stuck in "unloading" forever, and from there only a Home Assistant
        restart brings the camera back. The accessory goes before the driver,
        which would only get to it after the mDNS record is withdrawn.
        """
        driver = self._driver
        accessory = self._accessory
        driver_started = self._driver_started
        self._driver = None
        self._accessory = None
        self._source = None
        self._driver_started = False

        await _bounded("data stream server", self._data_stream_server.async_stop())
        if accessory is not None:
            await _bounded("accessory", accessory.stop(), ACCESSORY_STOP_SECONDS)
        if driver is not None and (
            # pyhap's own stop assumes a driver that started: it unregisters an
            # mDNS service that was never registered and cancels a cleanup
            # that was never scheduled.
            not driver_started
            # It also unregisters mDNS before it closes the HAP socket, so a
            # step that gave up halfway can leave the reserved port held.
            or not await _bounded("accessory driver", driver.async_stop())
        ):
            _close_hap_server(driver)
        await _bounded(
            "recording state store", self._recording_state_store.async_flush()
        )
        LOGGER.debug("Stopped the accessory of %s", self._entry.title)

    def _create_driver(
        self,
        source_ip: str,
        config: HomeKitSecureVideoConfigData,
        async_zeroconf: AsyncZeroconf,
    ) -> HomeKitSecureVideoAccessoryDriver:
        """Build the driver; the pyhap loader reads its resources from disk."""
        return HomeKitSecureVideoAccessoryDriver(
            self._notify_status_listeners,
            address=source_ip,
            port=config["port"],
            pincode=config["pairing_code"].encode(),
            persist_file=str(pairing_file(self._hass, self._entry.entry_id)),
            loop=self._hass.loop,
            async_zeroconf_instance=async_zeroconf,
        )

    def _notify_status_listeners(self) -> None:
        """Fire every registered status listener, unless Home Assistant is stopping."""
        if self._final_status is not None:
            return
        for listener in list(self._status_listeners):
            listener()
