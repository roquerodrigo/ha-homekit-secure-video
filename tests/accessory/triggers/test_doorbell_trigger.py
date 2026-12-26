from unittest.mock import MagicMock

import pytest
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from pyhap.loader import Loader

from custom_components.homekit_secure_video.accessory.triggers import (
    HomeKitSecureVideoDoorbellTrigger,
)

SENSOR = "binary_sensor.porch_doorbell"


@pytest.fixture
def press():
    return MagicMock()


@pytest.fixture
def trigger(hass, press):
    hass.states.async_set(SENSOR, STATE_OFF)
    service = Loader().get_service("Doorbell")
    service.get_characteristic("ProgrammableSwitchEvent").broker = MagicMock(
        publish=press
    )
    trigger = HomeKitSecureVideoDoorbellTrigger(hass, service, SENSOR)
    trigger.start()
    yield trigger
    trigger.stop()


async def _show(hass, *states):
    for state, attributes in states:
        hass.states.async_set(SENSOR, state, attributes)
        await hass.async_block_till_done()


async def test_each_time_the_sensor_turns_on_is_a_press(hass, trigger, press):
    await _show(hass, (STATE_ON, {}), (STATE_OFF, {}), (STATE_ON, {}))

    assert [call.args[0] for call in press.call_args_list] == [0, 0]


async def test_an_attribute_that_changes_is_not_a_press(hass, trigger, press):
    await _show(hass, (STATE_ON, {}), (STATE_ON, {"friendly_name": "Bell"}))

    press.assert_called_once()


async def test_a_sensor_that_comes_back_is_not_a_press(hass, trigger, press):
    await _show(hass, (STATE_UNAVAILABLE, {}), (STATE_ON, {}))

    press.assert_not_called()


async def test_a_stopped_trigger_does_not_follow_the_sensor(hass, trigger, press):
    trigger.stop()

    await _show(hass, (STATE_ON, {}))

    press.assert_not_called()
