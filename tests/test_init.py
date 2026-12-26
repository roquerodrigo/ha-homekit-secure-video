from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry

from custom_components.homekit_secure_video import (
    async_migrate_entry,
    async_remove_config_entry_device,
)
from custom_components.homekit_secure_video.const import DOMAIN
from custom_components.homekit_secure_video.issues import async_review_recorder_health
from custom_components.homekit_secure_video.storage import pairing_file


async def test_setup_entry_loads_successfully(hass, setup_integration):
    assert setup_integration.state == ConfigEntryState.LOADED


async def test_setup_entry_creates_its_entities(hass, setup_integration):
    counts = {"sensor": 2, "binary_sensor": 2, "image": 1, "button": 1}
    for platform, expected in counts.items():
        assert len(hass.states.async_all(platform)) == expected, platform


async def test_setup_entry_starts_the_accessory(
    hass, setup_integration, mock_accessory_driver
):
    assert mock_accessory_driver.async_start.await_count == 1


async def test_setup_entry_registers_no_update_listener(hass, setup_integration):
    # The reconfigure step reloads the entry itself; a listener on top of it
    # would republish the accessory twice for every change.
    assert setup_integration.update_listeners == []


async def test_unload_entry_succeeds(hass, setup_integration):
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    assert setup_integration.state == ConfigEntryState.NOT_LOADED


async def test_unload_entry_stops_the_accessory(
    hass, setup_integration, mock_accessory_driver
):
    await hass.config_entries.async_unload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert mock_accessory_driver.async_stop.await_count == 1


async def test_unload_entry_makes_entities_unavailable(hass, setup_integration):
    await hass.config_entries.async_unload(setup_integration.entry_id)
    await hass.async_block_till_done()
    for state in hass.states.async_all("sensor"):
        assert state.state == "unavailable"


async def test_reload_entry_restores_loaded_state(hass, setup_integration):
    await hass.config_entries.async_reload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert setup_integration.state == ConfigEntryState.LOADED


async def test_setup_entry_retries_when_the_port_is_taken(
    hass,
    config_entry,
    camera_state,
    mock_camera_accessory,
    mock_data_stream_server,
    mock_source_probe,
):
    with patch(
        "custom_components.homekit_secure_video.accessory.manager"
        ".HomeKitSecureVideoAccessoryDriver"
    ) as driver_class:
        driver_class.return_value.async_start = AsyncMock(
            side_effect=OSError("address already in use")
        )
        await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    assert config_entry.state == ConfigEntryState.SETUP_RETRY


async def test_remove_entry_deletes_the_pairing_state(hass, setup_integration):
    persist_file = pairing_file(hass, setup_integration.entry_id)
    persist_file.write_text("{}", encoding="utf-8")

    await hass.config_entries.async_remove(setup_integration.entry_id)
    await hass.async_block_till_done()

    assert not persist_file.exists()


async def test_device_of_the_entry_cannot_be_deleted(hass, setup_integration):
    registry = dr.async_get(hass)
    device = registry.async_get_device_by_identifier(
        (DOMAIN, setup_integration.entry_id), setup_integration.entry_id
    )
    assert device is not None
    assert not await async_remove_config_entry_device(hass, setup_integration, device)


async def test_stale_device_can_be_deleted(hass, setup_integration):
    registry = dr.async_get(hass)
    stale = registry.async_get_or_create(
        config_entry_id=setup_integration.entry_id,
        identifiers={(DOMAIN, "gone")},
    )
    assert await async_remove_config_entry_device(hass, setup_integration, stale)


async def test_the_pairing_code_survives_a_reload(hass, setup_integration):
    code = setup_integration.data["pairing_code"]

    await hass.config_entries.async_reload(setup_integration.entry_id)
    await hass.async_block_till_done()

    assert setup_integration.data["pairing_code"] == code


async def test_remove_entry_forgets_the_recording_state(
    hass, hass_storage, setup_integration
):
    key = f"homekit_secure_video.{setup_integration.entry_id}.recording"
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": {}}

    await hass.config_entries.async_remove(setup_integration.entry_id)
    await hass.async_block_till_done()

    assert key not in hass_storage


async def test_removing_an_entry_leaves_no_issue(hass, setup_integration):
    entry_id = setup_integration.entry_id
    async_review_recorder_health(hass, setup_integration, failing=True)

    await hass.config_entries.async_unload(entry_id)
    async_review_recorder_health(hass, setup_integration, failing=True)
    await hass.config_entries.async_remove(entry_id)

    assert not issue_registry.async_get(hass).async_get_issue(
        DOMAIN, f"{entry_id}_recorder_unavailable"
    )


async def test_a_later_version_keeps_its_pairing(hass, config_entry):
    hass.config_entries.async_update_entry(config_entry, version=4)
    data = dict(config_entry.data)

    assert not await async_migrate_entry(hass, config_entry)

    assert config_entry.data == data
