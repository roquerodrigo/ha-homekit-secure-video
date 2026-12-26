from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.const import STATE_OFF, STATE_ON

from custom_components.homekit_secure_video.accessory.camera_accessory import (
    HomeKitSecureVideoCameraAccessory,
)
from custom_components.homekit_secure_video.accessory.driver import (
    HomeKitSecureVideoAccessoryDriver,
)
from custom_components.homekit_secure_video.datastream import (
    HomeKitSecureVideoDataStreamServer,
)
from custom_components.homekit_secure_video.source import (
    HomeKitSecureVideoCameraSource,
)

from ..builders import write
from ..conftest import (
    CAMERA_ENTITY_ID,
    DOORBELL_ENTITY_ID,
    MOTION_ENTITY_ID,
    PAIRING_CODE,
    SOURCE_PROFILE,
)
from ..streaming.requests import STREAM_REQUEST


@pytest.fixture
def make_accessory(hass, tmp_path):
    def make(entry):
        driver = HomeKitSecureVideoAccessoryDriver(
            lambda: None,
            address="127.0.0.1",
            port=21064,
            pincode=PAIRING_CODE.encode(),
            persist_file=str(tmp_path / "accessory.state"),
            loop=hass.loop,
        )
        return HomeKitSecureVideoCameraAccessory(
            driver,
            hass,
            entry,
            HomeKitSecureVideoCameraSource(
                hass, "ffmpeg", CAMERA_ENTITY_ID, SOURCE_PROFILE
            ),
            HomeKitSecureVideoDataStreamServer(),
            stream_address="127.0.0.1",
            version="1.2.3",
        )

    return make


@pytest.fixture
async def accessory(hass, make_accessory, config_entry):
    hass.states.async_set(MOTION_ENTITY_ID, STATE_OFF)
    hass.states.async_set(DOORBELL_ENTITY_ID, STATE_OFF)
    accessory = make_accessory(config_entry)
    yield accessory
    await accessory.stop()


def _value(accessory, service, characteristic):
    return accessory.get_service(service).get_characteristic(characteristic).value


async def test_the_accessory_describes_itself(accessory):
    information = {
        name: _value(accessory, "AccessoryInformation", name)
        for name in ("FirmwareRevision", "Manufacturer", "Model", "SerialNumber")
    }

    assert information == {
        "FirmwareRevision": "1.2.3",
        "Manufacturer": "Home Assistant",
        "Model": "HomeKit Secure Video Camera",
        "SerialNumber": CAMERA_ENTITY_ID,
    }


async def test_linking_a_doorbell_keeps_the_ids_already_assigned(
    accessory, make_accessory, config_entry_without_doorbell
):
    def ids(accessory):
        return {
            (service.display_name, characteristic.display_name): (
                accessory.iid_manager.get_iid(characteristic)
            )
            for service in accessory.services
            for characteristic in service.characteristics
        }

    without_doorbell = ids(make_accessory(config_entry_without_doorbell))

    assert ("Doorbell", "ProgrammableSwitchEvent") not in without_doorbell
    assert without_doorbell.items() <= ids(accessory).items()


async def test_the_pairing_code_is_never_printed(accessory, capsys):
    accessory.setup_message()

    assert capsys.readouterr().out == ""


async def test_snapshot_comes_from_the_camera_entity(hass, accessory):
    image = MagicMock(content=b"jpeg-bytes")
    with patch(
        "homeassistant.components.camera.async_get_image", AsyncMock(return_value=image)
    ) as get_image:
        snapshot = await accessory.async_get_snapshot(
            {"image-width": 640, "image-height": 480}
        )

    assert snapshot == b"jpeg-bytes"
    get_image.assert_awaited_once_with(hass, CAMERA_ENTITY_ID, width=640, height=480)


async def test_reconfiguring_a_stream_is_accepted(accessory):
    assert await accessory.reconfigure_stream({}, STREAM_REQUEST)


async def test_the_sensors_are_followed_while_the_accessory_runs(hass, accessory):
    await accessory.run()
    with patch.object(accessory, "publish") as publish:
        hass.states.async_set(MOTION_ENTITY_ID, STATE_ON)
        hass.states.async_set(DOORBELL_ENTITY_ID, STATE_ON)
        await hass.async_block_till_done()
    published = {call.args[1].display_name for call in publish.call_args_list}

    assert _value(accessory, "MotionSensor", "MotionDetected") is True
    assert published == {"MotionDetected", "ProgrammableSwitchEvent"}

    await accessory.stop()
    hass.states.async_set(MOTION_ENTITY_ID, STATE_OFF)
    await hass.async_block_till_done()

    assert _value(accessory, "MotionSensor", "MotionDetected") is True


async def test_the_motion_sensor_is_active_while_the_camera_is(accessory):
    operating_mode = accessory.get_service("CameraOperatingMode")
    assert _value(accessory, "MotionSensor", "StatusActive") is True

    write(operating_mode, "HomeKitCameraActive", 0)
    assert _value(accessory, "MotionSensor", "StatusActive") is False

    write(operating_mode, "HomeKitCameraActive", 1)
    assert _value(accessory, "MotionSensor", "StatusActive") is True


async def test_whatever_homekit_writes_is_reported(accessory):
    status, state = MagicMock(), MagicMock()
    accessory.set_status_changed_callback(status)
    accessory.set_recording_state_changed_callback(state)

    write(accessory.get_service("CameraOperatingMode"), "EventSnapshotsActive", 0)
    write(accessory.get_service("CameraRecordingManagement"), "RecordingAudioActive", 0)

    assert status.call_count == 2
    assert state.call_count == 2


async def test_restoring_a_camera_that_was_off_mirrors_it_on_the_sensor(accessory):
    state = MagicMock()
    accessory.set_recording_state_changed_callback(state)

    accessory.restore_recording_state(
        accessory.recording.state | {"homekit_camera_active": False}
    )

    assert _value(accessory, "MotionSensor", "StatusActive") is False
    state.assert_not_called()


async def test_a_recorder_that_breaks_down_is_reported(accessory):
    health = MagicMock()
    accessory.set_recorder_health_callback(health)

    supervisor = accessory.recording._supervisor
    supervisor._failures = 3
    supervisor._report_health()

    health.assert_called_once()
    assert accessory.recording.is_recorder_unhealthy
