import threading
from unittest.mock import patch

import pytest
from homeassistant.const import STATE_OFF, STATE_ON
from pyhap.loader import Loader

from custom_components.homekit_secure_video.accessory.triggers import (
    HomeKitSecureVideoMotionTrigger,
)

SENSOR = "binary_sensor.porch_motion"


@pytest.fixture
def service():
    service = Loader().get_service("MotionSensor")
    service.add_characteristic(Loader().get_char("StatusActive"))
    return service


@pytest.fixture
def detected(service):
    return service.get_characteristic("MotionDetected")


@pytest.fixture
def trigger(hass, service):
    trigger = HomeKitSecureVideoMotionTrigger(hass, service, SENSOR)
    yield trigger
    trigger.stop()


async def test_the_sensor_is_mirrored(hass, trigger, detected):
    trigger.start()
    assert detected.value is False

    hass.states.async_set(SENSOR, STATE_ON)
    await hass.async_block_till_done()
    assert detected.value is True

    hass.states.async_set(SENSOR, STATE_OFF)
    await hass.async_block_till_done()
    assert detected.value is False


async def test_motion_that_is_already_there_is_reported(hass, trigger, detected):
    hass.states.async_set(SENSOR, STATE_ON)

    trigger.start()

    assert detected.value is True


async def test_a_sensor_that_is_removed_changes_nothing(hass, trigger, detected):
    hass.states.async_set(SENSOR, STATE_ON)
    trigger.start()

    hass.states.async_remove(SENSOR)
    await hass.async_block_till_done()

    assert detected.value is True


async def test_the_state_reaches_homekit_on_the_event_loop(hass, trigger, detected):
    trigger.start()
    threads = []

    with patch.object(
        type(detected),
        "set_value",
        lambda *_arguments: threads.append(threading.current_thread()),
    ):
        hass.states.async_set(SENSOR, STATE_ON)
        await hass.async_block_till_done()

    assert threads == [threading.current_thread()]


async def test_a_stopped_trigger_does_not_follow_the_sensor(hass, trigger, detected):
    trigger.start()
    trigger.stop()

    hass.states.async_set(SENSOR, STATE_ON)
    await hass.async_block_till_done()

    assert detected.value is False


async def test_without_a_sensor_motion_never_ends(hass, service, detected):
    HomeKitSecureVideoMotionTrigger(hass, service, None).start()

    assert detected.value is True


async def test_homekit_is_told_whether_the_trigger_is_live(trigger, service):
    active = service.get_characteristic("StatusActive")

    trigger.set_active(active=True)
    assert active.value is True

    trigger.set_active(active=False)
    assert active.value is False
