"""One ffmpeg process that serves a live view."""

import asyncio
from typing import TYPE_CHECKING, Final

from ..const import LOGGER
from ..ffmpeg import async_end_process, read_error_lines, redact

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..ffmpeg import TaskFactory
    from .command import HomeKitSecureVideoLiveStreamCommand

STDERR_BUFFER_BYTES: Final = 64 * 1024


class HomeKitSecureVideoLiveView:
    """One ffmpeg process that serves a live view."""

    def __init__(
        self,
        ffmpeg_binary: str,
        command: HomeKitSecureVideoLiveStreamCommand,
        create_task: TaskFactory,
        ended: Callable[[HomeKitSecureVideoLiveView], None],
    ) -> None:
        """Take what to run, and who to tell when it ends on its own."""
        self._ffmpeg_binary = ffmpeg_binary
        self._command = command
        self._create_task = create_task
        self._ended = ended
        self._process: asyncio.subprocess.Process | None = None
        self._watcher: asyncio.Task[None] | None = None

    @property
    def is_running(self) -> bool:
        """Return whether the ffmpeg process is still alive."""
        return self._process is not None and self._process.returncode is None

    async def async_start(self) -> bool:
        """Start ffmpeg, and return whether it is there to be watched."""
        command = self._command
        LOGGER.debug(
            "Starting live stream: ffmpeg %s",
            redact(" ".join(command.arguments), command.secrets),
        )
        try:
            self._process = await asyncio.create_subprocess_exec(
                self._ffmpeg_binary,
                *command.arguments,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
                limit=STDERR_BUFFER_BYTES,
            )
        except OSError as exception:
            LOGGER.error(
                "Failed to start ffmpeg for the live stream: %s", exception.strerror
            )
            return False
        self._watcher = self._create_task(self._async_watch(self._process), "live view")
        return self.is_running

    async def async_stop(self) -> None:
        """End the live view, and wait until ffmpeg is gone."""
        watcher = self._watcher
        self._watcher = None
        if watcher is not None:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)

    async def _async_watch(self, process: asyncio.subprocess.Process) -> None:
        """
        Own the process until it ends, whoever ends it.

        Nothing else notices ffmpeg leaving on its own: the controller may never
        send a stop, and the slot the live view holds stays taken until it does.
        """
        try:
            async for line in read_error_lines(process, self._command.secrets):
                LOGGER.debug("Live stream ffmpeg: %s", line)
            await process.wait()
        finally:
            await async_end_process(process)
        LOGGER.debug("The live stream ended, ffmpeg exit code %s", process.returncode)
        self._ended(self)
