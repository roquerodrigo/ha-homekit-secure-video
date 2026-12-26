"""Keeps the recorder running exactly while HomeKit wants recordings."""

import asyncio
from typing import TYPE_CHECKING, Final

from ...const import LOGGER
from ...ffmpeg import describe_error
from ...source import source_matches_configuration
from .recording_command import HomeKitSecureVideoRecordingCommand

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine

    from ...ffmpeg import TaskFactory
    from ...source import HomeKitSecureVideoCameraSource
    from ..configuration import HomeKitSecureVideoSelectedConfiguration
    from .recorder import HomeKitSecureVideoRecorder
    from .recording_demand import HomeKitSecureVideoRecordingDemand

RESTART_DELAY_SECONDS: Final = 5
MAX_RESTART_DELAY_SECONDS: Final = 300
# A run this long counts as the camera having worked, so the next failure
# starts backing off from the beginning again.
HEALTHY_RUN_SECONDS: Final = 60
# This many failures in a row without a healthy run is a camera that is not
# recording at all, which is worth telling the user about rather than leaving
# in the log.
UNHEALTHY_FAILURES: Final = 3


class HomeKitSecureVideoRecorderSupervisor:
    """
    Keeps the recorder running exactly while HomeKit wants recordings.

    Nothing else brings a recorder back: a request that arrives with none running
    is rejected before a session exists. Every attempt that does not end with a
    running recorder is therefore followed by another one, further apart each time.
    """

    def __init__(  # noqa: PLR0913 -- one dependency per collaborator
        self,
        recorder: HomeKitSecureVideoRecorder,
        source: HomeKitSecureVideoCameraSource,
        demand: Callable[[], HomeKitSecureVideoRecordingDemand | None],
        *,
        reencode: bool,
        create_task: TaskFactory,
        health_changed: Callable[[], None],
    ) -> None:
        """Take the recorder, the camera to record and what HomeKit wants of it."""
        self._recorder = recorder
        self._source = source
        self._demand = demand
        self._reencode = reencode
        self._create_task = create_task
        self._health_changed = health_changed
        self._recorded: HomeKitSecureVideoRecordingDemand | None = None
        self._started_at: float | None = None
        self._failures = 0
        self._is_unhealthy = False
        # HomeKit writes several characteristics in a burst when it configures
        # the camera, and each write asks for a synchronisation. Without this
        # lock they would all find no recorder running, and each start its own.
        self._lock = asyncio.Lock()
        self._is_sync_pending = False
        self._restart: asyncio.Task[None] | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._stopped = False
        recorder.set_stream_ended_callback(self._handle_stream_ended)

    @property
    def is_unhealthy(self) -> bool:
        """Return whether the recorder keeps failing to stay up."""
        return self._is_unhealthy

    def request_sync(self) -> None:
        """
        Ask for one synchronisation, however many events ask for it at once.

        A hub retrying a recording rewrites the negotiated configuration
        thousands of times a minute, and one task per write piled up behind
        the lock until the process ran out of memory.
        """
        if self._stopped or self._is_sync_pending:
            return
        self._is_sync_pending = True
        self._run(self._async_sync(), "recorder synchronisation")

    async def async_stop(self) -> None:
        """Stop recording for good."""
        self._stopped = True
        tasks = tuple(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self._recorder.async_stop()

    def _run(
        self, coroutine: Coroutine[None, None, None], name: str
    ) -> asyncio.Task[None]:
        """Run work that must not go on once the accessory is stopped."""
        task = self._create_task(coroutine, name)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    def _handle_stream_ended(self) -> None:
        """Bring the recorder back after ffmpeg stopped on its own."""
        started_at = self._started_at
        self._started_at = None
        if started_at is not None and (
            asyncio.get_running_loop().time() - started_at >= HEALTHY_RUN_SECONDS
        ):
            self._failures = 0
        self._schedule_restart()

    def _schedule_restart(self) -> None:
        """Try again later, unless that is already going to happen."""
        self._report_health()
        if self._stopped or self._restart is not None:
            return
        delay = min(
            RESTART_DELAY_SECONDS * 2**self._failures, MAX_RESTART_DELAY_SECONDS
        )
        self._failures += 1
        LOGGER.debug("Restarting the recorder in %s seconds", delay)
        self._restart = self._run(self._async_restart(delay), "recorder restart")

    async def _async_restart(self, delay: float) -> None:
        """Start the recorder again after a while."""
        await asyncio.sleep(delay)
        self._restart = None
        await self._async_sync()

    async def _async_sync(self) -> None:
        """Bring the recorder in line with HomeKit, and try again if it fails."""
        async with self._lock:
            self._is_sync_pending = False
            try:
                if self._stopped or await self._async_apply(self._demand()):
                    return
            except Exception as exception:  # noqa: BLE001 -- only a cancellation ends the attempts
                LOGGER.error(
                    "Failed to record %s: %s",
                    self._source.entity_id,
                    describe_error(exception),
                )
        self._schedule_restart()

    async def _async_apply(
        self, demand: HomeKitSecureVideoRecordingDemand | None
    ) -> bool:
        """Do what HomeKit currently wants, and return whether it worked."""
        if demand is None:
            self._recorded = None
            self._failures = 0
            self._report_health()
            await self._recorder.async_stop()
            return True

        # A running recorder is left alone only while it still encodes what
        # HomeKit is asking for: ffmpeg takes both once, when it starts.
        if self._recorder.is_running and self._recorded == demand:
            return True

        address = await self._source.async_usable_address()
        if address is None:
            return False
        has_audio = demand.with_audio and await self._source.async_has_audio(address)

        self._recorded = demand
        started_at = asyncio.get_running_loop().time()
        self._started_at = started_at
        if not await self._recorder.async_start(
            HomeKitSecureVideoRecordingCommand(
                input_source=address,
                configuration=demand.configuration,
                source_has_audio=has_audio,
                reencode=self._has_to_reencode(demand.configuration),
                source_level=self._source.profile.video_level,
            )
        ):
            return False
        self._run(self._async_confirm_health(started_at), "recorder health")
        return True

    async def _async_confirm_health(self, started_at: float) -> None:
        """
        Count a run that lasted as the camera having recovered.

        Waiting for the run to end would keep the issue up — and the backoff
        long — for a camera that is recording perfectly well again.
        """
        await asyncio.sleep(HEALTHY_RUN_SECONDS)
        if self._started_at != started_at or not self._recorder.is_running:
            return
        self._failures = 0
        self._report_health()

    def _report_health(self) -> None:
        """
        Tell when the recorder stops being able to stay up, and when it is back.

        Every failure is a clip the camera did not record, and all of it lives
        in the log: without this a camera can go a whole night without a single
        recording and say so nowhere the user looks.
        """
        is_unhealthy = self._failures >= UNHEALTHY_FAILURES
        if is_unhealthy != self._is_unhealthy:
            self._is_unhealthy = is_unhealthy
            try:
                self._health_changed()
            except Exception:  # noqa: BLE001 -- a broken listener must not end the attempts
                LOGGER.exception("Failed to report the health of the recorder")

    def _has_to_reencode(
        self, configuration: HomeKitSecureVideoSelectedConfiguration
    ) -> bool:
        """
        Decide whether the recording has to be re-encoded.

        Turning re-encoding off is a choice about CPU, not about correctness:
        a hub silently discards a recording that is not what it negotiated, so
        the option is honoured only while the camera already sends exactly
        that.
        """
        if self._reencode:
            return True
        profile = self._source.profile
        if source_matches_configuration(profile, configuration):
            return False
        LOGGER.info(
            "Re-encoding the recording of %s despite the option: the camera "
            "sends %sx%s at %s fps and HomeKit negotiated %sx%s at %s fps",
            self._source.entity_id,
            profile.width,
            profile.height,
            profile.frame_rate,
            configuration.width,
            configuration.height,
            configuration.frame_rate,
        )
        return True
