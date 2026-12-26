import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.recording.configuration import (
    parse_selected_configuration,
)
from custom_components.homekit_secure_video.recording.encoding import (
    HomeKitSecureVideoRecorderSupervisor,
    HomeKitSecureVideoRecordingDemand,
)
from custom_components.homekit_secure_video.recording.encoding import (
    recorder_supervisor as module,
)

from ...builders import create_task, selected_tlv
from ...installation import eventually

CONFIGURATION = parse_selected_configuration(selected_tlv())
MATCHING = HomeKitSecureVideoSourceProfile(
    video_codec="h264", video_level=41, width=1920, height=1080, frame_rate=30.0
)


class Demand:
    """What HomeKit wants, which the test changes."""

    def __init__(self):
        self.current = HomeKitSecureVideoRecordingDemand(CONFIGURATION, with_audio=True)

    def __call__(self):
        return self.current


@pytest.fixture
def demand():
    return Demand()


@pytest.fixture
def recorder():
    """Stand in for the recorder: one that runs from the moment it is started."""
    recorder = MagicMock(is_running=False)

    async def start(_command):
        recorder.is_running = True
        return True

    async def stop():
        recorder.is_running = False

    recorder.async_start = AsyncMock(side_effect=start)
    recorder.async_stop = AsyncMock(side_effect=stop)
    return recorder


@pytest.fixture
def source():
    return MagicMock(
        entity_id="camera.porch",
        profile=MATCHING,
        async_usable_address=AsyncMock(return_value="rtsp://camera/stream"),
        async_has_audio=AsyncMock(return_value=True),
    )


@pytest.fixture
def health():
    return []


@pytest.fixture
def make_supervisor(recorder, source, demand, health):
    def make(*, reencode=True):
        supervisor = HomeKitSecureVideoRecorderSupervisor(
            recorder,
            source,
            demand,
            reencode=reencode,
            create_task=create_task,
            health_changed=lambda: health.append(supervisor.is_unhealthy),
        )
        return supervisor

    return make


@pytest.fixture
async def supervisor(make_supervisor):
    supervisor = make_supervisor()
    yield supervisor
    await supervisor.async_stop()


@pytest.fixture
def impatient():
    """Shorten the pause between two attempts."""
    with patch.object(module, "RESTART_DELAY_SECONDS", 0.001):
        yield


def _end(recorder):
    """End ffmpeg on its own."""
    recorder.is_running = False
    recorder.set_stream_ended_callback.call_args.args[0]()


async def _sync(supervisor):
    supervisor.request_sync()
    await eventually(lambda: not supervisor._is_sync_pending)
    await eventually(lambda: not supervisor._lock.locked())


async def test_the_recorder_runs_while_homekit_wants_it(supervisor, recorder, demand):
    await _sync(supervisor)

    [command] = recorder.async_start.await_args.args
    assert command.input_source == "rtsp://camera/stream"
    assert command.configuration == CONFIGURATION
    assert command.source_has_audio is True
    assert command.source_level == 41

    demand.current = None
    await _sync(supervisor)

    assert not recorder.is_running


async def test_an_unchanged_demand_leaves_the_recorder_alone(supervisor, recorder):
    await _sync(supervisor)
    await _sync(supervisor)

    recorder.async_start.assert_awaited_once()


async def test_turning_the_audio_off_restarts_the_recorder(
    supervisor, recorder, source, demand
):
    await _sync(supervisor)
    demand.current = HomeKitSecureVideoRecordingDemand(CONFIGURATION, with_audio=False)
    await _sync(supervisor)

    assert recorder.async_start.await_count == 2
    assert recorder.async_start.await_args.args[0].source_has_audio is False
    source.async_has_audio.assert_awaited_once()


async def test_a_storm_of_requests_is_one_synchronisation(supervisor, source):
    """A hub retrying a recording rewrites the configuration thousands of times."""
    answer = asyncio.Event()

    async def resolve():
        await answer.wait()
        return "rtsp://camera/stream"

    source.async_usable_address.side_effect = resolve
    supervisor.request_sync()
    for _ in range(1000):
        supervisor.request_sync()

    # The one that resolves the address, and the one that looks again afterwards.
    assert len(supervisor._tasks) == 2
    answer.set()
    await eventually(lambda: not supervisor._is_sync_pending)
    source.async_usable_address.assert_awaited_once()


@pytest.mark.parametrize(
    "break_it",
    [
        lambda _recorder, source: source.async_usable_address.configure_mock(
            side_effect=[None, None, "rtsp://camera/stream"]
        ),
        lambda recorder, _source: recorder.async_start.configure_mock(
            side_effect=[False, False, True]
        ),
        lambda recorder, _source: recorder.async_start.configure_mock(
            side_effect=[ValueError("a"), RuntimeError("b"), True]
        ),
    ],
    ids=["camera", "ffmpeg", "unexpected"],
)
async def test_an_attempt_that_fails_is_followed_by_another(
    supervisor, recorder, source, impatient, break_it
):
    break_it(recorder, source)

    supervisor.request_sync()

    await eventually(lambda: source.async_usable_address.await_count == 3)
    await eventually(lambda: supervisor._started_at is not None)


async def test_a_recorder_that_ends_on_its_own_is_started_again(
    supervisor, recorder, impatient
):
    await _sync(supervisor)

    _end(recorder)

    await eventually(lambda: recorder.async_start.await_count == 2)


async def test_each_failure_waits_longer(supervisor, source):
    source.async_usable_address.return_value = None
    waited = []

    async def sleep(delay):
        waited.append(delay)
        if len(waited) == 8:
            await asyncio.Event().wait()

    with patch.object(module.asyncio, "sleep", sleep):
        supervisor.request_sync()
        async with asyncio.timeout(5):
            while len(waited) < 8:
                await asyncio.tasks.sleep(0)

    assert waited == [5, 10, 20, 40, 80, 160, 300, 300]


async def test_only_one_restart_is_ever_pending(supervisor, source):
    source.async_usable_address.return_value = None

    await _sync(supervisor)
    restart = supervisor._restart
    await _sync(supervisor)

    assert supervisor._restart is restart
    assert supervisor._failures == 1


async def test_a_run_that_lasted_starts_the_delays_over(supervisor, recorder):
    await _sync(supervisor)
    supervisor._failures = 5

    with patch.object(module, "HEALTHY_RUN_SECONDS", 0):
        _end(recorder)

    assert supervisor._failures == 1


async def test_a_recorder_that_keeps_failing_is_reported_once(
    supervisor, source, health, impatient
):
    source.async_usable_address.return_value = None

    supervisor.request_sync()
    await eventually(lambda: source.async_usable_address.await_count >= 6)

    assert health == [True]
    assert module.UNHEALTHY_FAILURES == 3


async def test_a_recorder_that_stays_up_is_reported_as_recovered(
    supervisor, source, health, impatient
):
    source.async_usable_address.return_value = None
    supervisor.request_sync()
    await eventually(lambda: health == [True])

    with patch.object(module, "HEALTHY_RUN_SECONDS", 0):
        source.async_usable_address.return_value = "rtsp://camera/stream"
        await eventually(lambda: health == [True, False])


async def test_a_run_that_was_replaced_does_not_count_as_recovered(
    supervisor, recorder
):
    await _sync(supervisor)
    supervisor._failures = 3

    with patch.object(module, "HEALTHY_RUN_SECONDS", 0):
        await supervisor._async_confirm_health(started_at=-1.0)

    assert supervisor._failures == 3


async def test_switching_recording_off_forgets_the_failures(
    supervisor, source, demand, health, impatient
):
    source.async_usable_address.return_value = None
    supervisor.request_sync()
    await eventually(lambda: health == [True])

    demand.current = None
    supervisor.request_sync()

    await eventually(lambda: health == [True, False])


async def test_stopping_calls_off_an_attempt(supervisor, recorder, source):
    source.async_usable_address.side_effect = asyncio.Event().wait
    supervisor.request_sync()

    await supervisor.async_stop()

    recorder.async_start.assert_not_awaited()
    recorder.async_stop.assert_awaited()


async def test_a_stopped_supervisor_starts_nothing(supervisor, recorder):
    await supervisor.async_stop()

    supervisor.request_sync()
    _end(recorder)

    assert supervisor._tasks == set()
    recorder.async_start.assert_not_awaited()


@pytest.mark.parametrize(
    ("reencode", "profile", "expected"),
    [
        (True, MATCHING, True),
        (False, MATCHING, False),
        (False, HomeKitSecureVideoSourceProfile(video_codec="h264", width=896), True),
    ],
)
async def test_only_a_matching_source_is_copied(
    make_supervisor, recorder, source, reencode, profile, expected
):
    source.profile = profile
    supervisor = make_supervisor(reencode=reencode)

    await _sync(supervisor)

    assert recorder.async_start.await_args.args[0].reencode is expected
    await supervisor.async_stop()


async def test_a_broken_listener_does_not_end_the_attempts(
    supervisor, source, impatient, caplog
):
    source.async_usable_address.return_value = None
    supervisor._health_changed = MagicMock(side_effect=RuntimeError("broken"))

    supervisor.request_sync()

    await eventually(lambda: source.async_usable_address.await_count >= 6)
    supervisor._health_changed.assert_called_once()
    assert "Failed to report the health" in caplog.text


def test_a_run_has_to_last_to_count_as_healthy():
    assert module.HEALTHY_RUN_SECONDS == 60
