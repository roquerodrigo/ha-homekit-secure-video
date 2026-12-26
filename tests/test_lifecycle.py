"""What is left running, and what comes back, when something goes wrong."""

import asyncio
from base64 import b64encode
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.exceptions import HomeAssistantError

from .controller import Controller
from .installation import ENTRY_ID, SOURCE, eventually
from .live_view_requests import SRTP_KEY, SRTP_SALT
from .test_compatibility import SELECTED_CONFIGURATION

RESTART_DELAY = (
    "custom_components.homekit_secure_video.recording.encoding.recorder_supervisor"
    ".RESTART_DELAY_SECONDS"
)
RESET_PAIRING = "button.porch_reset_pairing"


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


async def _press_reset(hass):
    await hass.services.async_call(
        "button", "press", {"entity_id": RESET_PAIRING}, blocking=True
    )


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


async def test_waiting_for_the_camera_does_not_hold_home_assistant(hass, installation):
    await installation.publish()
    installation.ffmpeg.behave("crash")
    _start_recording(installation)
    await eventually(lambda: installation.ffmpeg.started)
    await eventually(lambda: not installation.ffmpeg.running)
    await asyncio.sleep(0.1)

    async with asyncio.timeout(2):
        await hass.async_block_till_done()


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


async def test_two_resets_at_once_publish_one_accessory(installation):
    entry = await installation.publish()
    manager = entry.runtime_data.accessory_manager

    await asyncio.gather(manager.async_reset_pairing(), manager.async_reset_pairing())

    assert len(installation.listening) == 1
    assert installation.announced == 1


async def test_a_reload_during_a_reset_publishes_one_accessory(hass, installation):
    await installation.publish()
    calls = installation.stream_source.await_count
    answer = _hold(installation)
    press = asyncio.create_task(_press_reset(hass))
    await eventually(lambda: installation.stream_source.await_count > calls)

    reload = asyncio.create_task(hass.config_entries.async_reload(ENTRY_ID))
    await asyncio.sleep(0.1)
    answer.set()
    await asyncio.gather(press, reload, return_exceptions=True)
    await hass.async_block_till_done()

    assert len(installation.listening) == 1
    assert installation.announced == 1


async def test_a_reset_during_an_unload_publishes_nothing(hass, installation):
    entry = await installation.publish()
    manager = entry.runtime_data.accessory_manager

    unload = asyncio.create_task(hass.config_entries.async_unload(ENTRY_ID))
    await asyncio.sleep(0)
    reset = asyncio.create_task(manager.async_reset_pairing())
    await asyncio.gather(unload, reset, return_exceptions=True)

    assert installation.listening == []
    assert installation.announced == 0


async def test_the_log_never_holds_a_password_or_a_key(installation, caplog):
    installation.ffmpeg.behave("talkative")
    await installation.publish()
    controller = _start_recording(installation)
    _, session = await _watch(installation)
    await asyncio.sleep(0.5)
    controller.stop_live_view(session)
    await installation.unload()

    log = _own_log(caplog)
    assert "Arguments" in log
    assert "viewer:example" not in log
    assert b64encode(SRTP_KEY + SRTP_SALT).decode() not in log


async def test_nothing_outlives_home_assistant(hass, installation):
    await installation.publish()
    _start_recording(installation)
    await _watch(installation)
    await eventually(lambda: len(installation.ffmpeg.running) == 2)

    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()

    assert installation.ffmpeg.running == []
    assert installation.listening == []
    assert installation.announced == 0
    # The camera is as it was: it comes back with the next start.
    mode = hass.states.get("sensor.porch_homekit_camera_mode")
    assert mode.state == "stream_and_record"


async def test_an_unload_collects_every_process_that_ignores_it(installation):
    installation.ffmpeg.behave("stubborn")
    await installation.publish()
    _start_recording(installation)
    for _ in range(3):
        await _watch(installation)
    await eventually(lambda: len(installation.ffmpeg.running) == 4)
    await asyncio.sleep(0.5)

    await installation.unload()

    assert installation.ffmpeg.running == []
    assert installation.listening == []


async def _stop_home_assistant(hass):
    """Stop it the way it stops, and return how long the integrations took."""
    started = asyncio.get_running_loop().time()
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    return asyncio.get_running_loop().time() - started


async def test_home_assistant_does_not_wait_for_a_setup(hass, installation):
    installation.ffmpeg.sends([], hangs=True)
    setup = asyncio.create_task(installation.publish("camera_that_does_not_answer"))
    await eventually(lambda: installation.ffmpeg.probes_running)

    assert await _stop_home_assistant(hass) < 5

    assert installation.ffmpeg.probes_running == []
    await asyncio.gather(setup, return_exceptions=True)
    assert installation.listening == []
    assert installation.announced == 0


async def test_home_assistant_does_not_wait_for_a_reset(hass, installation):
    entry = await installation.publish()
    installation.ffmpeg.sends([], hangs=True)
    reset = asyncio.create_task(
        entry.runtime_data.accessory_manager.async_reset_pairing()
    )
    await eventually(lambda: installation.ffmpeg.probes_running)

    assert await _stop_home_assistant(hass) < 5

    assert installation.ffmpeg.probes_running == []
    await asyncio.gather(reset, return_exceptions=True)
    assert installation.listening == []
    assert installation.announced == 0


async def test_a_stop_while_announcing_withdraws_the_announcement(hass, installation):
    installation.announcing.clear()
    setup = asyncio.create_task(installation.publish())
    await eventually(lambda: installation.announced)

    assert await _stop_home_assistant(hass) < 5

    installation.announcing.set()
    await asyncio.gather(setup, return_exceptions=True)
    assert installation.listening == []
    assert installation.announced == 0


async def test_a_reset_cancelled_while_announcing_can_be_repeated(installation):
    """Zeroconf refuses a name that the interrupted start left registered."""
    entry = await installation.publish()
    manager = entry.runtime_data.accessory_manager
    installation.announcing.clear()
    reset = asyncio.create_task(manager.async_reset_pairing())
    register = installation.zeroconf.async_register_service
    await eventually(lambda: register.await_count == 2)

    reset.cancel()
    await asyncio.gather(reset, return_exceptions=True)
    installation.announcing.set()
    await manager.async_reset_pairing()

    assert len(installation.listening) == 1
    assert installation.announced == 1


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


async def test_an_unloaded_entry_does_not_listen_to_the_stop(hass, installation):
    listening = hass.bus.async_listeners().get(EVENT_HOMEASSISTANT_STOP, 0)
    await installation.publish()
    published = hass.bus.async_listeners()[EVENT_HOMEASSISTANT_STOP]

    await installation.unload()

    left = hass.bus.async_listeners().get(EVENT_HOMEASSISTANT_STOP, 0)
    assert left == published - 1 >= listening
