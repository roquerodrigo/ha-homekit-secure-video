async def test_paired_binary_sensor_follows_the_accessory(
    hass, setup_integration, mock_accessory_driver
):
    assert hass.states.get("binary_sensor.front_door_paired").state == "off"

    mock_accessory_driver.state.paired = True
    setup_integration.runtime_data.coordinator.async_handle_status_change()
    await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.front_door_paired").state == "on"


async def test_the_sensor_describes_itself(hass, setup_integration):
    state = hass.states.get("binary_sensor.front_door_paired")

    assert state.attributes["icon"] == "mdi:link-variant"
