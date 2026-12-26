"""What is left running, and what comes back, when something goes wrong."""

import asyncio
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError

from .controller import Controller
from .installation import SOURCE, eventually
from .test_compatibility import SELECTED_CONFIGURATION

RESTART_DELAY = (
    "custom_components.homekit_secure_video.recording.encoding.recorder_supervisor"
    ".RESTART_DELAY_SECONDS"
)


def _start_recording(installation):
    controller = Controller(installation.driver)
    controller.write(
        ("204", "209", SELECTED_CONFIGURATION),
        ("204", "B0", 1),
    )
    return controller


def _own_log(caplog):
    """Return what the integration logged, without what HAP-python did."""
    return "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components")
    )


def _hold(installation):
    """Keep the camera from telling its address until the event is set."""
    answer = asyncio.Event()

    async def resolve(*_arguments):
        await answer.wait()
        return SOURCE

    installation.stream_source.side_effect = resolve
    return answer


async def _watch(installation):
    """Open a live view and wait until ffmpeg serves it."""
    controller = Controller(installation.driver)
    session = controller.set_up_endpoints()
    before = len(installation.ffmpeg.started)
    controller.start_live_view(session)
    await eventually(lambda: len(installation.ffmpeg.started) > before)
    return controller, session


@pytest.mark.parametrize(
    "refusal",
    [HomeAssistantError("unavailable"), RuntimeError(f"fault from {SOURCE}")],
    ids=["home assistant", "library of the camera"],
)
async def test_recording_comes_back_with_the_camera(installation, caplog, refusal):
    await installation.publish()
    with patch(RESTART_DELAY, 0.05):
        installation.ffmpeg.behave("crash")
        _start_recording(installation)
        await eventually(lambda: installation.ffmpeg.started)
        installation.stream_source.side_effect = refusal
        calls = installation.stream_source.await_count
        await eventually(lambda: installation.stream_source.await_count > calls)

        installation.ffmpeg.behave("")
        installation.stream_source.side_effect = None

        await eventually(lambda: installation.ffmpeg.running)
    assert "viewer:example" not in _own_log(caplog)


async def test_a_camera_that_fails_in_its_own_way_defers_the_setup(
    hass, installation, caplog
):
    installation.stream_source.side_effect = RuntimeError(f"fault from {SOURCE}")

    with pytest.raises(AssertionError):
        await installation.publish()

    assert installation.entry.state is ConfigEntryState.SETUP_RETRY
    assert "viewer:example" not in installation.entry.reason
    assert "viewer:example" not in caplog.text
    assert installation.listening == []


async def test_recording_comes_back_with_the_stream_of_the_camera(installation):
    await installation.publish()
    with patch(RESTART_DELAY, 0.05):
        installation.stream_source.return_value = None
        calls = installation.stream_source.await_count
        _start_recording(installation)
        await eventually(lambda: installation.stream_source.await_count > calls)

        installation.stream_source.return_value = SOURCE

        await eventually(lambda: installation.ffmpeg.running)


async def test_a_live_view_closed_while_opening_leaves_nothing(installation):
    await installation.publish()
    controller = Controller(installation.driver)
    answer = _hold(installation)
    session = controller.set_up_endpoints()
    calls = installation.stream_source.await_count
    controller.start_live_view(session)
    await eventually(lambda: installation.stream_source.await_count > calls)

    controller.stop_live_view(session)
    await asyncio.sleep(0.05)
    answer.set()
    await asyncio.sleep(0.5)

    assert installation.ffmpeg.running == []
    assert controller.live_view_is_available


async def test_a_probe_that_is_cancelled_leaves_nothing(hass, installation):
    entry = await installation.publish()
    installation.ffmpeg.sends([], hangs=True)
    before = len(installation.ffmpeg.probes_started)
    probe = asyncio.create_task(
        entry.runtime_data.accessory_manager.async_probe_camera()
    )
    await eventually(lambda: len(installation.ffmpeg.probes_started) > before)

    probe.cancel()
    await asyncio.gather(probe, return_exceptions=True)

    assert installation.ffmpeg.probes_running == []


async def test_a_failure_after_publishing_withdraws_the_accessory(hass, installation):
    with (
        patch(
            "custom_components.homekit_secure_video"
            ".HomeKitSecureVideoPairingNotification.async_create",
            side_effect=RuntimeError("broken"),
        ),
        pytest.raises(AssertionError),
    ):
        await installation.publish()

    assert installation.entry.state is ConfigEntryState.SETUP_ERROR
    assert len(installation.drivers) == 1
    assert installation.listening == []
    assert installation.announced == 0
