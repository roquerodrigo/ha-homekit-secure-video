"""End of a child process."""

import asyncio
import contextlib
from typing import Final

from ..const import LOGGER

TERMINATE_SECONDS: Final = 3
KILL_SECONDS: Final = 2
# The longest that ending one process takes, for whoever sets a limit around it.
PROCESS_END_SECONDS: Final = TERMINATE_SECONDS + KILL_SECONDS


async def async_end_process(process: asyncio.subprocess.Process) -> bytes:
    """
    End a process, asking first and killing it if it stays, and collect it.

    Returns what was left in its error pipe, so nobody else may be reading its
    pipes by now. A caller cancelled meanwhile kills the process at once.
    """
    errors = b""
    try:
        if process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.terminate()
        errors = await _async_collect(process, TERMINATE_SECONDS)
    finally:
        if process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            errors += await _async_collect(process, KILL_SECONDS)
            if process.returncode is None:
                LOGGER.warning(
                    "Gave up waiting for process %s to exit after killing it",
                    process.pid,
                )
    return errors


async def _async_collect(
    process: asyncio.subprocess.Process, timeout_seconds: float
) -> bytes:
    """
    Wait for the process to leave, but not forever.

    A process that still writes into a full pipe would never leave, and
    ``communicate`` empties the pipes while it waits. A pipe that broke has nothing
    left to empty.
    """
    try:
        async with asyncio.timeout(timeout_seconds):
            try:
                _, errors = await process.communicate()
            except OSError:
                await process.wait()
                return b""
    except TimeoutError:
        return b""
    return errors or b""
