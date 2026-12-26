async def test_reset_pairing_button_republishes_the_accessory(
    hass, setup_integration, mock_accessory_driver
):
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.front_door_reset_pairing"},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert mock_accessory_driver.async_stop.await_count == 1
    assert mock_accessory_driver.async_start.await_count == 2


async def test_the_button_describes_itself(hass, setup_integration):
    state = hass.states.get("button.front_door_reset_pairing")

    assert state.attributes["icon"] == "mdi:restore"
