import asyncio
import logging
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.homekit_secure_video.streaming import parse_stream_request
from custom_components.homekit_secure_video.streaming.command import (
    HomeKitSecureVideoLiveStreamCommand,
)
from custom_components.homekit_secure_video.streaming.live_view import (
    HomeKitSecureVideoLiveView,
)

from ..builders import FakeProcess, create_task
from ..installation import eventually
from .requests import AUDIO_REQUEST

SOURCE = "rtsp://viewer:hunter2@camera/stream"
COMMAND = HomeKitSecureVideoLiveStreamCommand(
    input_source=SOURCE,
    request=parse_stream_request(AUDIO_REQUEST),
    source_has_audio=True,
)


@pytest.fixture
def ended():
    return []


@pytest.fixture
def view(ended):
    return HomeKitSecureVideoLiveView("ffmpeg", COMMAND, create_task, ended.append)


async def _start(view, process):
    with patch(
        "asyncio.create_subprocess_exec", AsyncMock(return_value=process)
    ) as spawn:
        started = await view.async_start()
    assert spawn.call_args.args == ("ffmpeg", *COMMAND.arguments)
    return started


async def test_a_view_runs_until_it_is_stopped(view, ended):
    process = FakeProcess()

    assert await _start(view, process)
    assert view.is_running

    await view.async_stop()
    await view.async_stop()

    assert process.requests == ["terminate"]
    assert not view.is_running
    assert ended == []


async def test_a_process_that_died_at_once_is_no_view(view):
    process = FakeProcess()
    process.leave(1)

    assert not await _start(view, process)


async def test_a_missing_ffmpeg_is_reported(view, caplog):
    with patch(
        "asyncio.create_subprocess_exec",
        AsyncMock(side_effect=FileNotFoundError(2, "No such file")),
    ):
        assert not await view.async_start()

    assert "Failed to start ffmpeg for the live stream: No such file" in caplog.text


async def test_a_view_that_ends_on_its_own_says_so(view, ended):
    process = FakeProcess()
    await _start(view, process)

    process.leave(0)
    await eventually(lambda: ended)

    assert ended == [view]
    assert process.requests == []


async def test_what_ffmpeg_says_is_read_and_redacted(view, caplog):
    caplog.set_level(logging.DEBUG)
    process = FakeProcess()
    await _start(view, process)

    process.stderr.feed_data(f"Input {SOURCE}: not found\n".encode())
    process.stderr.feed_data(b"-srtp_out_params YXVkaW9rZXk= c3JydHBrZXk=\n")
    await eventually(lambda: "srtp_out_params *** ***" in caplog.text)

    assert "Live stream ffmpeg: Input rtsp://***@camera/***: not found" in caplog.text
    for secret in ("hunter2", "YXVkaW9rZXk=", "c3JydHBrZXk="):
        assert secret not in caplog.text
    await view.async_stop()


async def test_a_line_longer_than_the_buffer_does_not_end_the_view(view, caplog):
    caplog.set_level(logging.DEBUG)
    process = FakeProcess()
    process.stderr = asyncio.StreamReader(limit=100)
    await _start(view, process)

    process.stderr.feed_data(b"x" * 500 + b"\nstill here\n")

    await eventually(lambda: "still here" in caplog.text)
    assert view.is_running
    await view.async_stop()
