from ..conftest import CAMERA_MODE


async def test_camera_mode_sensor_reports_the_homekit_mode(hass, setup_integration):
    state = hass.states.get("sensor.front_door_homekit_camera_mode")

    assert state.state == CAMERA_MODE
    assert state.attributes["options"] == [
        "off",
        "detect_activity",
        "stream",
        "stream_and_record",
    ]


async def test_camera_mode_sensor_follows_the_accessory(
    hass, setup_integration, mock_camera_accessory
):
    mock_camera_accessory.recording.camera_mode = "stream_and_record"
    setup_integration.runtime_data.coordinator.async_handle_status_change()
    await hass.async_block_till_done()

    assert (
        hass.states.get("sensor.front_door_homekit_camera_mode").state
        == "stream_and_record"
    )


async def test_the_sensor_describes_itself(hass, setup_integration):
    state = hass.states.get("sensor.front_door_homekit_camera_mode")

    assert state.attributes["icon"] == "mdi:cctv"
