"""What is left running, and what comes back, when something goes wrong."""

import asyncio
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState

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
