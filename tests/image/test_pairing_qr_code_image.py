from dataclasses import replace

from ..conftest import SETUP_URI


def _image(hass):
    return hass.data["image"].get_entity("image.front_door_pairing_qr_code")


async def test_qr_code_image_renders_the_setup_payload(hass, setup_integration):
    entity = _image(hass)
    image = await entity.async_image()

    assert image is not None
    assert image.startswith(b"\x89PNG")
    assert entity.content_type == "image/png"


async def test_qr_code_image_is_rendered_once_per_payload(hass, setup_integration):
    entity = _image(hass)

    first = await entity.async_image()
    second = await entity.async_image()

    assert first is second


async def test_qr_code_image_is_empty_without_a_payload(
    hass, setup_integration, mock_camera_accessory
):
    entity = _image(hass)
    mock_camera_accessory.xhm_uri.return_value = ""
    setup_integration.runtime_data.coordinator.async_handle_status_change()
    await hass.async_block_till_done()

    assert await entity.async_image() is None


async def test_qr_code_image_restamps_on_a_new_payload(hass, setup_integration):
    entity = _image(hass)
    await entity.async_image()
    stamped_at = entity.image_last_updated

    setup_integration.runtime_data.coordinator.async_set_updated_data(
        replace(
            setup_integration.runtime_data.coordinator.data, setup_uri=f"{SETUP_URI}NEW"
        )
    )
    await hass.async_block_till_done()

    assert entity.image_last_updated > stamped_at


async def test_qr_code_image_keeps_its_timestamp_across_status_changes(
    hass, setup_integration
):
    entity = _image(hass)
    stamped_at = entity.image_last_updated

    for streaming in (True, False, True):
        setup_integration.runtime_data.coordinator.async_set_updated_data(
            replace(
                setup_integration.runtime_data.coordinator.data, streaming=streaming
            )
        )
        await hass.async_block_till_done()

    assert entity.image_last_updated == stamped_at


async def test_the_image_describes_itself(hass, setup_integration):
    state = hass.states.get("image.front_door_pairing_qr_code")

    assert state.attributes["icon"] == "mdi:qrcode"
