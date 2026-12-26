import asyncio
import sys
from unittest.mock import patch

import pytest

from custom_components.homekit_secure_video.ffmpeg import (
    PROCESS_END_SECONDS,
    async_end_process,
)
from custom_components.homekit_secure_video.ffmpeg.process_end import (
    KILL_SECONDS,
    TERMINATE_SECONDS,
)

from ..builders import FakeProcess

MODULE = "custom_components.homekit_secure_video.ffmpeg.process_end"
STUBBORN = "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);"
# Leaves only after writing more than a pipe holds, as ffmpeg does with a file.
TIDY = """
import os, signal, time
def leave(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    os.write(1, bytes(1000000))
    os._exit(0)
signal.signal(signal.SIGTERM, leave)
"""


async def _start(program):
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-S",
        "-c",
        f"{program}\nprint('ready', flush=True)\nimport time\ntime.sleep(60)",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    assert await process.stdout.readline() == b"ready\n"
    return process


async def test_a_process_that_writes_as_it_leaves_is_not_killed():
    process = await _start(TIDY)

    await async_end_process(process)

    assert process.returncode == 0


async def test_a_process_that_ignores_the_request_is_killed():
    process = await _start(STUBBORN)

    with patch(f"{MODULE}.TERMINATE_SECONDS", 0.1):
        await async_end_process(process)

    assert process.returncode == -9


async def test_a_cancelled_caller_does_not_leave_the_process():
    process = await _start(STUBBORN)
    ending = asyncio.create_task(async_end_process(process))
    await asyncio.sleep(0.05)

    ending.cancel()
    await asyncio.gather(ending, return_exceptions=True)

    assert ending.cancelled()
    assert process.returncode == -9


async def test_what_was_left_in_the_error_pipe_is_returned():
    process = FakeProcess(stderr=b"Connection refused\n")
    process.leave(8)

    assert await async_end_process(process) == b"Connection refused\n"
    assert process.requests == []


async def test_a_lost_exit_notification_does_not_hold_the_caller(caplog):
    process = FakeProcess(is_reported=False)

    with (
        patch(f"{MODULE}.TERMINATE_SECONDS", 0.01),
        patch(f"{MODULE}.KILL_SECONDS", 0.01),
    ):
        await async_end_process(process)

    assert process.requests == ["terminate", "kill"]
    assert "Gave up waiting for process 4242" in caplog.text


@pytest.mark.parametrize("steps", [TERMINATE_SECONDS + KILL_SECONDS])
def test_the_published_limit_covers_both_steps(steps):
    assert steps == PROCESS_END_SECONDS


async def test_a_pipe_that_broke_does_not_stop_the_end_of_the_process():
    process = FakeProcess()
    process.stdout.set_exception(ConnectionResetError())

    assert await async_end_process(process) == b""

    assert process.returncode == 255
