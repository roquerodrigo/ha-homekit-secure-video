async def test_recording_binary_sensor_follows_the_accessory(
    hass, setup_integration, mock_camera_accessory
):
    assert hass.states.get("binary_sensor.front_door_recording").state == "off"

    mock_camera_accessory.recording.is_in_flight = True
    setup_integration.runtime_data.coordinator.async_handle_status_change()
    await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.front_door_recording").state == "on"


async def test_the_sensor_describes_itself(hass, setup_integration):
    state = hass.states.get("binary_sensor.front_door_recording")

    assert state.attributes["icon"] == "mdi:record-rec"
    assert state.attributes["device_class"] == "running"
