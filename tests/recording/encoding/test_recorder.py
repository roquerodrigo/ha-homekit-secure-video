import asyncio
import struct
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.homekit_secure_video.recording.configuration import (
    parse_selected_configuration,
)
from custom_components.homekit_secure_video.recording.encoding import (
    HomeKitSecureVideoRecorder,
)
from custom_components.homekit_secure_video.recording.encoding import recorder as module
from custom_components.homekit_secure_video.recording.encoding.recording_command import (  # noqa: E501
    HomeKitSecureVideoRecordingCommand,
)

from ...builders import FakeProcess, create_task, mp4_box, selected_tlv
from ...installation import eventually

COMMAND = HomeKitSecureVideoRecordingCommand(
    input_source="rtsp://admin:hunter2@camera/stream",
    configuration=parse_selected_configuration(selected_tlv()),
    source_has_audio=False,
)
INITIALIZATION = mp4_box(b"ftyp") + mp4_box(b"moov")


def _fragment(body: bytes) -> bytes:
    return mp4_box(b"moof") + mp4_box(b"mdat", body)


@pytest.fixture
def ended():
    return []


@pytest.fixture
async def recorder(ended):
    recorder = HomeKitSecureVideoRecorder("ffmpeg", create_task)
    recorder.set_stream_ended_callback(lambda: ended.append(True))
    yield recorder
    await recorder.async_stop()


async def _start(recorder, process):
    with patch("asyncio.create_subprocess_exec", AsyncMock(return_value=process)):
        assert await recorder.async_start(COMMAND)


async def test_the_prebuffer_fills(recorder):
    assert recorder.diagnostics == {
        "running": False,
        "has_initialization_segment": False,
        "prebuffer_capacity": 0,
        "prebuffered_fragments": 0,
        "prebuffered_bytes": 0,
    }

    await _start(
        recorder, FakeProcess(INITIALIZATION + _fragment(b"one") + _fragment(b"two"))
    )

    await eventually(lambda: len(recorder.prebuffered_fragments) == 2)
    assert recorder.initialization_segment == INITIALIZATION
    assert recorder.prebuffered_fragments == (_fragment(b"one"), _fragment(b"two"))
    assert recorder.diagnostics == {
        "running": True,
        "has_initialization_segment": True,
        "prebuffer_capacity": 3,
        "prebuffered_fragments": 2,
        "prebuffered_bytes": 2 * len(_fragment(b"one")),
    }


async def test_a_subscriber_gets_every_fragment(recorder):
    process = FakeProcess(INITIALIZATION)
    await _start(recorder, process)
    queue = recorder.subscribe()

    process.stdout.feed_data(_fragment(b"live"))
    async with asyncio.timeout(5):
        assert await queue.get() == _fragment(b"live")

    recorder.unsubscribe(queue)
    process.stdout.feed_data(_fragment(b"later"))
    await eventually(lambda: len(recorder.prebuffered_fragments) == 2)
    assert queue.empty()


async def test_a_subscriber_that_falls_behind_drops_fragments(recorder, caplog):
    process = FakeProcess(INITIALIZATION)
    await _start(recorder, process)
    queue = recorder.subscribe()

    process.stdout.feed_data(_fragment(b"x") * (module.SUBSCRIBER_QUEUE_SIZE + 2))

    await eventually(lambda: "subscriber is behind" in caplog.text)
    assert queue.qsize() == module.SUBSCRIBER_QUEUE_SIZE


async def test_a_missing_ffmpeg_is_reported(recorder, caplog):
    with patch(
        "asyncio.create_subprocess_exec",
        AsyncMock(side_effect=FileNotFoundError(2, "No such file")),
    ):
        assert not await recorder.async_start(COMMAND)

    assert not recorder.is_running
    assert "Failed to start ffmpeg for recording: No such file" in caplog.text


async def test_stopping_clears_the_state_and_reports_nothing(recorder, ended):
    process = FakeProcess(INITIALIZATION + _fragment(b"one"))
    await _start(recorder, process)
    await eventually(lambda: recorder.prebuffered_fragments)

    await recorder.async_stop()

    assert process.requests == ["terminate"]
    assert not recorder.is_running
    assert recorder.initialization_segment is None
    assert recorder.prebuffered_fragments == ()
    assert ended == []


async def test_the_end_of_the_output_ends_the_process_too(recorder, ended, caplog):
    """The end of the output is not the end of the process."""
    process = FakeProcess(
        INITIALIZATION, b"rtsp://admin:hunter2@camera/stream: Connection refused\n"
    )
    await _start(recorder, process)

    process.close_output()
    await eventually(lambda: ended)

    assert process.requests == ["terminate"]
    assert not recorder.is_running
    assert recorder.initialization_segment is None
    assert "ffmpeg exit code 255" in caplog.text
    assert "Connection refused" in caplog.text
    assert "hunter2" not in caplog.text


async def test_the_last_words_of_a_crash_are_logged(recorder, ended, caplog):
    process = FakeProcess(stderr=b"\n".join(b"line %d" % n for n in range(20)))
    process.leave(8)

    await _start(recorder, process)
    await eventually(lambda: ended)

    assert process.requests == []
    assert "ffmpeg exit code 8: line 10 / line 11" in caplog.text
    assert "line 19" in caplog.text


async def test_a_silent_crash_still_tells_its_exit_code(recorder, ended, caplog):
    process = FakeProcess()
    process.leave(0)

    await _start(recorder, process)
    await eventually(lambda: ended)

    assert "ffmpeg exit code 0\n" in caplog.text


async def test_an_output_that_stalls_ends_ffmpeg(recorder, ended, caplog):
    """A camera that lost power leaves ffmpeg alive, waiting on a dead socket."""
    process = FakeProcess(INITIALIZATION + _fragment(b"one"))

    with patch.object(module, "STALLED_OUTPUT_SECONDS", 0.05):
        await _start(recorder, process)
        await eventually(lambda: ended)

    assert process.requests == ["terminate"]
    assert "produced nothing" in caplog.text


async def test_an_output_that_goes_on_is_not_taken_for_stalled(recorder, ended):
    """The deadline covers the gap between fragments, not the length of the run."""
    process = FakeProcess(INITIALIZATION)

    with patch.object(module, "STALLED_OUTPUT_SECONDS", 0.2):
        await _start(recorder, process)
        for _ in range(5):
            await asyncio.sleep(0.1)
            process.stdout.feed_data(_fragment(b"one"))
        assert recorder.is_running

    assert ended == []


@pytest.mark.parametrize("is_expected", [True, False])
async def test_an_output_that_cannot_be_read_ends_ffmpeg(
    recorder, ended, caplog, is_expected
):
    process = FakeProcess(INITIALIZATION + struct.pack(">I", 4) + b"moof")
    if not is_expected:
        process.stdout.set_exception(OSError("broken pipe"))

    await _start(recorder, process)
    await eventually(lambda: ended)

    assert process.requests == ["terminate"]
    assert "could not be read" in caplog.text


async def test_the_error_pipe_is_emptied_while_recording(recorder):
    process = FakeProcess(INITIALIZATION, b"past duration too large\n" * 10000)

    await _start(recorder, process)

    await eventually(lambda: not process.stderr._buffer)
    assert recorder.is_running


def test_a_slow_camera_has_time_to_start():
    assert module.STALLED_OUTPUT_SECONDS == 30
