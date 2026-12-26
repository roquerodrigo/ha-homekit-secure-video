"""
Contract with the cameras that are already paired.

HomeKit stores the ids of the accessory, of its services and of its
characteristics, and a home hub does not negotiate the recording again. Nothing
here can change without breaking the automations and the recordings of a paired
camera. ``fixtures/published_accessories.json`` holds what a controller reads.
"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.homekit_secure_video.const import DOMAIN

from .controller import Controller
from .installation import ENTRY_ID, SCENARIOS

PUBLISHED = json.loads(
    (Path(__file__).parent / "fixtures" / "published_accessories.json").read_text(
        encoding="utf-8"
    )
)
# What HomeKit wrote when it chose 1920x1080 at 15 fps out of the offer.
SELECTED_CONFIGURATION = PUBLISHED["recording_state"]["selected_configuration"]
STATE_KEYS = {
    "mac",
    "config_version",
    "paired_clients",
    "client_properties",
    "accessories_hash",
    "client_uuid_to_bytes",
    "private_key",
    "public_key",
}
CONTROLLER = "4b1d2c3a-0000-4000-8000-000000000001"
PAIRED_STATE = {
    "mac": "02:00:00:00:00:01",
    "config_version": 7,
    "paired_clients": {CONTROLLER: "11" * 32},
    "client_properties": {CONTROLLER: {"permissions": 1}},
    "accessories_hash": PUBLISHED["motion_and_doorbell"]["hash"],
    "client_uuid_to_bytes": {CONTROLLER: CONTROLLER.encode().hex()},
    "accessory_states": {},
    "private_key": "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
    "public_key": "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
}


@pytest.fixture
def state_file(hass_config_dir):
    return Path(hass_config_dir, ".storage", f"homekit_secure_video.{ENTRY_ID}.state")


async def _description(driver):
    """Return what a controller reads, without the version of the integration."""
    if hasattr(driver, "async_get_accessories"):
        # HAP-python 6 asks the delegates, as it does for a controller.
        description = await driver.async_get_accessories()
    else:
        description = driver.get_accessories()
    [accessory] = json.loads(json.dumps(description))["accessories"]
    [firmware] = [
        characteristic
        for service in accessory["services"]
        for characteristic in service["characteristics"]
        if characteristic["type"] == "52"
    ]
    assert firmware.pop("value")
    return accessory


@pytest.mark.parametrize("scenario", SCENARIOS)
async def test_the_published_accessory(installation, scenario):
    await installation.publish(scenario)

    [driver] = installation.drivers
    assert await _description(driver) == PUBLISHED[scenario]["accessory"]
    assert driver.state.accessories_hash == PUBLISHED[scenario]["hash"]


async def test_the_advertisement(installation, state_file):
    state_file.write_text(json.dumps(PAIRED_STATE), encoding="utf-8")

    entry = await installation.publish()

    advertised = installation.zeroconf.async_register_service.call_args.args[0]
    assert advertised.name == "Porch 000001._hap._tcp.local."
    assert advertised.port == entry.data["port"]
    assert advertised.parsed_addresses() == ["127.0.0.1"]
    assert advertised.decoded_properties == {
        "md": "Porch",
        "pv": "1.1",
        "id": "02:00:00:00:00:01",
        "c#": "7",
        "s#": "1",
        "ff": "0",
        "ci": "17",
        "sf": "0",
        "sh": PUBLISHED["setup_hash"],
    }
    [driver] = installation.drivers
    assert driver.state.pincode == b"123-45-678"
    assert [str(client) for client in driver.state.paired_clients] == [CONTROLLER]
    assert json.loads(state_file.read_text(encoding="utf-8")) == PAIRED_STATE


async def test_the_pairing_is_stored_next_to_the_entry(installation, state_file):
    assert not state_file.exists()

    await installation.publish()

    stored = json.loads(state_file.read_text(encoding="utf-8"))
    assert stored.keys() >= STATE_KEYS


async def test_what_homekit_negotiated_is_stored(hass, hass_storage, installation):
    await installation.publish()
    Controller(installation.driver).write(
        ("204", "209", SELECTED_CONFIGURATION),
        ("204", "B0", 1),
        ("204", "226", 0),
        ("21A", "225", 0),
    )
    await hass.config_entries.async_unload(ENTRY_ID)

    stored = hass_storage[f"homekit_secure_video.{ENTRY_ID}.recording"]
    assert stored["version"] == 1
    assert stored["data"] == PUBLISHED["recording_state"]


async def test_what_homekit_negotiated_is_restored(hass_storage, installation):
    key = f"homekit_secure_video.{ENTRY_ID}.recording"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": PUBLISHED["recording_state"],
    }

    await installation.publish()

    read = Controller(installation.driver).read(
        ("204", "209"), ("204", "B0"), ("204", "226"), ("21A", "225")
    )
    assert read == [SELECTED_CONFIGURATION, 1, 0, 0]


@pytest.mark.parametrize("version", [1, 2])
async def test_entries_of_earlier_versions_migrate(installation, version):
    entry = await installation.publish(version=version)

    assert entry.version == 3
    assert entry.data["setup_id"] == "1AB2"
    assert entry.data["pairing_code"] != "123-45-678"
    [driver] = installation.drivers
    assert driver.state.pincode.decode() == entry.data["pairing_code"]
    assert await _description(driver) == PUBLISHED["motion_and_doorbell"]["accessory"]


async def test_the_entities_and_the_device(hass, installation):
    entry = await installation.publish()

    entities = {
        item.entity_id: (item.unique_id, item.translation_key)
        for item in er.async_entries_for_config_entry(er.async_get(hass), ENTRY_ID)
    }
    assert entities == {
        "binary_sensor.porch_paired": (f"{ENTRY_ID}_paired", "paired"),
        "binary_sensor.porch_recording": (f"{ENTRY_ID}_recording", "recording"),
        "button.porch_reset_pairing": (f"{ENTRY_ID}_reset_pairing", "reset_pairing"),
        "image.porch_pairing_qr_code": (
            f"{ENTRY_ID}_pairing_qr_code",
            "pairing_qr_code",
        ),
        "sensor.porch_homekit_camera_mode": (f"{ENTRY_ID}_camera_mode", "camera_mode"),
        "sensor.porch_last_recording": (f"{ENTRY_ID}_last_recording", "last_recording"),
    }
    [device] = dr.async_entries_for_config_entry(dr.async_get(hass), ENTRY_ID)
    assert device.identifiers == {(DOMAIN, ENTRY_ID)}
    assert (device.name, device.manufacturer, device.model) == (
        "Porch",
        "Home Assistant",
        "HomeKit Secure Video Camera",
    )
    assert hass.states.get("binary_sensor.porch_paired").state == "off"
    assert hass.states.get("binary_sensor.porch_recording").state == "off"
    assert hass.states.get("sensor.porch_last_recording").state == "unknown"
    mode = hass.states.get("sensor.porch_homekit_camera_mode")
    assert mode.state == "detect_activity"
    assert mode.attributes["options"] == [
        "off",
        "detect_activity",
        "stream",
        "stream_and_record",
    ]
    assert entry.title == "Porch"


async def test_the_pairing_code_is_offered_until_it_is_used(hass, installation):
    with patch(
        "homeassistant.components.persistent_notification.async_create"
    ) as create:
        await installation.publish()

    assert "123-45-678" in create.call_args.args[1]
    assert create.call_args.kwargs["notification_id"] == f"{DOMAIN}_{ENTRY_ID}_pairing"
