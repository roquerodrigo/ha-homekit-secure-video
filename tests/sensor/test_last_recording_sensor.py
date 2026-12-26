from datetime import UTC, datetime


async def test_last_recording_sensor_reports_when_a_clip_ended(
    hass, setup_integration, mock_camera_accessory
):
    assert hass.states.get("sensor.front_door_last_recording").state == "unknown"

    ended = datetime(2026, 8, 21, 15, 30, tzinfo=UTC)
    mock_camera_accessory.recording.last_recording = ended
    setup_integration.runtime_data.coordinator.async_handle_status_change()
    await hass.async_block_till_done()

    assert hass.states.get("sensor.front_door_last_recording").state == (
        "2026-08-21T15:30:00+00:00"
    )


async def test_the_sensor_describes_itself(hass, setup_integration):
    state = hass.states.get("sensor.front_door_last_recording")

    assert state.attributes["icon"] == "mdi:history"
    assert state.attributes["device_class"] == "timestamp"
