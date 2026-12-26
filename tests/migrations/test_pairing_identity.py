import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.homekit_secure_video.const import DOMAIN
from custom_components.homekit_secure_video.migrations import async_pin_pairing_identity

from ..conftest import CAMERA_ENTITY_ID, HAP_PORT, PAIRING_CODE, SETUP_ID

UNPINNED = {"camera_entity_id": CAMERA_ENTITY_ID, "port": HAP_PORT}
PINNED = {**UNPINNED, "pairing_code": PAIRING_CODE, "setup_id": SETUP_ID}


@pytest.fixture
def make_entry(hass):
    def make(version, data):
        entry = MockConfigEntry(domain=DOMAIN, version=version, data=data)
        entry.add_to_hass(hass)
        return entry

    return make


def test_an_entry_without_an_identity_gets_one(hass, make_entry):
    entry = make_entry(1, UNPINNED)

    async_pin_pairing_identity(hass, entry)

    assert entry.version == 3
    assert len(entry.data["pairing_code"]) == len(PAIRING_CODE)
    assert len(entry.data["setup_id"]) == len(SETUP_ID)
    assert entry.data.items() >= UNPINNED.items()


def test_only_the_code_the_old_sensor_recorded_is_replaced(hass, make_entry):
    entry = make_entry(2, PINNED)

    async_pin_pairing_identity(hass, entry)

    assert entry.version == 3
    assert entry.data["pairing_code"] != PAIRING_CODE
    assert entry.data["setup_id"] == SETUP_ID


def test_the_sensor_with_the_code_is_removed(hass, make_entry):
    entry = make_entry(2, PINNED)
    registry = er.async_get(hass)
    sensor = registry.async_get_or_create(
        "sensor", DOMAIN, f"{entry.entry_id}_pairing_code", config_entry=entry
    )

    async_pin_pairing_identity(hass, entry)

    assert registry.async_get(sensor.entity_id) is None
