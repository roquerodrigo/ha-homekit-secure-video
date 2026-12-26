"""Keeps a camera encoded as HomeKit recording fragments, ready to be sent."""

import asyncio
from collections import deque
from typing import TYPE_CHECKING, Final

from ...const import LOGGER
from ...ffmpeg import (
    async_end_process,
    describe_error,
    read_error_lines,
    redact,
)
from .fragmented_mp4 import read_segments
from .prebuffer import HomeKitSecureVideoPrebuffer

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...ffmpeg import TaskFactory
    from ...models import HomeKitSecureVideoRecorderDiagnostics
    from .recording_command import HomeKitSecureVideoRecordingCommand

SUBSCRIBER_QUEUE_SIZE: Final = 16
# What ffmpeg wrote before it gave up is the only account of why a camera
# stopped recording, and it is written right before the stream ends.
STDERR_LINES_KEPT: Final = 10
# A camera that loses power never closes its RTSP connection, and ffmpeg only
# ever reads from it, so nothing on this side finds out: ffmpeg waits on the
# socket for good. Well above what a slow camera takes to emit its first
# fragment, because the cost of a false alarm is a restart and a gap in the
# prebuffer.
STALLED_OUTPUT_SECONDS: Final = 30


class HomeKitSecureVideoRecorder:
    """
    Keeps a camera encoded as HomeKit recording fragments, ready to be sent.

    One ffmpeg process runs for as long as recording is enabled, feeding a
    prebuffer of recent fragments. When a recording starts there is therefore
    already footage from before the trigger, which is the whole point of
    Secure Video.
    """

    def __init__(self, ffmpeg_binary: str, create_task: TaskFactory) -> None:
        """Initialize an idle recorder."""
        self._ffmpeg_binary = ffmpeg_binary
        self._create_task = create_task
        self._process: asyncio.subprocess.Process | None = None
        self._run: asyncio.Task[None] | None = None
        self._prebuffer: HomeKitSecureVideoPrebuffer | None = None
        self._initialization_segment: bytes | None = None
        self._subscribers: list[asyncio.Queue[bytes]] = []
        self._stream_ended: Callable[[], None] | None = None

    def set_stream_ended_callback(self, callback: Callable[[], None]) -> None:
        """Register the callback fired when ffmpeg stops on its own."""
        self._stream_ended = callback

    @property
    def is_running(self) -> bool:
        """Return whether ffmpeg is alive."""
        return self._process is not None and self._process.returncode is None

    @property
    def initialization_segment(self) -> bytes | None:
        """Return the ftyp+moov segment every recording has to open with."""
        return self._initialization_segment

    @property
    def diagnostics(self) -> HomeKitSecureVideoRecorderDiagnostics:
        """Report what the recorder holds, for the diagnostics dump."""
        fragments = self.prebuffered_fragments
        return {
            "running": self.is_running,
            "has_initialization_segment": self._initialization_segment is not None,
            "prebuffer_capacity": self._prebuffer.capacity if self._prebuffer else 0,
            "prebuffered_fragments": len(fragments),
            "prebuffered_bytes": sum(len(fragment) for fragment in fragments),
        }

    @property
    def prebuffered_fragments(self) -> tuple[bytes, ...]:
        """Return the fragments recorded before now."""
        return self._prebuffer.fragments if self._prebuffer else ()

    async def async_start(self, command: HomeKitSecureVideoRecordingCommand) -> bool:
        """Start ffmpeg, which fills the prebuffer, and return whether it did."""
        await self.async_stop()
        configuration = command.configuration
        self._prebuffer = HomeKitSecureVideoPrebuffer(
            configuration.prebuffer_milliseconds, configuration.fragment_milliseconds
        )
        LOGGER.debug(
            "Starting recorder: ffmpeg %s",
            redact(" ".join(command.arguments), command.secrets),
        )
        try:
            process = await asyncio.create_subprocess_exec(
                self._ffmpeg_binary,
                *command.arguments,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exception:
            LOGGER.error("Failed to start ffmpeg for recording: %s", exception.strerror)
            return False

        self._process = process
        self._run = self._create_task(
            self._async_run(process, command.secrets), "recorder"
        )
        return True

    async def async_stop(self) -> None:
        """Stop ffmpeg, wait until it is gone and drop the prebuffer."""
        LOGGER.debug("Stopping the recorder")
        run = self._run
        self._run = None
        if run is not None:
            run.cancel()
            await asyncio.gather(run, return_exceptions=True)
        self._process = None

        if self._prebuffer is not None:
            self._prebuffer.clear()
        self._initialization_segment = None
        self._subscribers.clear()
        LOGGER.debug("Recorder stopped")

    def subscribe(self) -> asyncio.Queue[bytes]:
        """Return a queue receiving every fragment recorded from now on."""
        queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=SUBSCRIBER_QUEUE_SIZE)
        self._subscribers.append(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[bytes]) -> None:
        """Stop feeding a queue."""
        if queue in self._subscribers:
            self._subscribers.remove(queue)

    async def _async_run(
        self, process: asyncio.subprocess.Process, secrets: tuple[str, ...]
    ) -> None:
        """
        Own the process until it ends, whoever ends it.

        The end of the output is not the end of the process: ffmpeg can stop
        producing fragments while it is still alive. Left running, it would keep
        ``is_running`` answering True, which is what lets the hub open a recording
        against a recorder that has nothing left to send.
        """
        lines: deque[str] = deque(maxlen=STDERR_LINES_KEPT)
        try:
            reader = self._create_task(
                _async_keep_lines(process, secrets, lines), "recorder messages"
            )
            try:
                await self._async_read_segments(process)
            finally:
                reader.cancel()
                await asyncio.gather(reader, return_exceptions=True)
        finally:
            # What it left behind describes a stream that no longer exists.
            self._initialization_segment = None
            errors = await async_end_process(process)

        self._process = None
        lines.extend(
            redact(line.strip(), secrets)
            for line in errors.decode(errors="replace").splitlines()
            if line.strip()
        )
        LOGGER.warning(
            "The recorder stopped on its own, ffmpeg exit code %s%s",
            process.returncode,
            f": {' / '.join(lines)}" if lines else "",
        )
        if self._stream_ended is not None:
            self._stream_ended()

    async def _async_read_segments(self, process: asyncio.subprocess.Process) -> None:
        """Feed the prebuffer and the subscribers until the output ends or stalls."""
        if process.stdout is None:
            return

        loop = asyncio.get_running_loop()
        try:
            async with asyncio.timeout(STALLED_OUTPUT_SECONDS) as stall_deadline:
                async for is_initialization, payload in read_segments(process.stdout):
                    stall_deadline.reschedule(loop.time() + STALLED_OUTPUT_SECONDS)
                    if is_initialization:
                        self._initialization_segment = payload
                        continue

                    if self._prebuffer is not None:
                        self._prebuffer.append(payload)
                    self._publish(payload)
        except TimeoutError:
            LOGGER.warning(
                "The recorder produced nothing for %s seconds, restarting ffmpeg",
                STALLED_OUTPUT_SECONDS,
            )
        except Exception as exception:  # noqa: BLE001 -- whatever it is, ffmpeg starts over
            LOGGER.warning(
                "The recorder's output could not be read: %s",
                describe_error(exception),
            )

    def _publish(self, fragment: bytes) -> None:
        """Hand a fragment to every subscriber, dropping it when one is behind."""
        for queue in self._subscribers:
            try:
                queue.put_nowait(fragment)
            except asyncio.QueueFull:
                LOGGER.warning("Dropping a recording fragment: subscriber is behind")


async def _async_keep_lines(
    process: asyncio.subprocess.Process, secrets: tuple[str, ...], lines: deque[str]
) -> None:
    """Keep the last lines ffmpeg wrote, to explain why it stopped."""
    async for line in read_error_lines(process, secrets):
        lines.append(line)
