from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.homekit_secure_video.const import DOMAIN

from ..conftest import PAIRING_CODE


async def test_every_entity_belongs_to_the_entry_device(hass, setup_integration):
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, setup_integration.entry_id), setup_integration.entry_id
    )

    entries = er.async_entries_for_config_entry(
        entity_registry, setup_integration.entry_id
    )
    assert len(entries) == 6
    assert {entry.device_id for entry in entries} == {device.id}


async def test_no_entity_state_carries_the_pairing_code(hass, setup_integration):
    for state in hass.states.async_all():
        assert PAIRING_CODE not in state.state
        assert PAIRING_CODE not in str(state.attributes)
