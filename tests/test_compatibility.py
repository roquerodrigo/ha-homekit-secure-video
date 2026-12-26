"""
Contract with the cameras that are already paired.

HomeKit stores the ids of the accessory, of its services and of its
characteristics, and a home hub does not negotiate the recording again. Nothing
here can change without breaking the automations and the recordings of a paired
camera. ``fixtures/published_accessories.json`` holds what a controller reads.
"""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pyhap.accessory_driver import AccessoryDriver
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.homekit_secure_video.const import DOMAIN

from .fake_ffmpeg import FakeFfmpeg

PUBLISHED = json.loads(
    (Path(__file__).parent / "fixtures" / "published_accessories.json").read_text(
        encoding="utf-8"
    )
)
ENTRY_ID = "01JD0000000000000000000000"
CAMERA = "camera.porch"
MOTION = "binary_sensor.porch_motion"
DOORBELL = "binary_sensor.porch_doorbell"
SOURCE = "rtsp://viewer:example@192.0.2.10:554/live"
FULL_HD = {
    "codec_type": "video",
    "codec_name": "h264",
    "profile": "High",
    "level": 41,
    "width": 1920,
    "height": 1080,
    "avg_frame_rate": "20/1",
}
SQUARE = FULL_HD | {"width": 1536, "height": 1536, "avg_frame_rate": "30/1"}
SOUND = {"codec_type": "audio", "codec_name": "aac", "sample_rate": "16000"}

SCENARIOS = {
    "motion_and_doorbell": (
        {"motion_entity_id": MOTION, "doorbell_entity_id": DOORBELL},
        {},
        [FULL_HD, SOUND],
    ),
    "motion_only": ({"motion_entity_id": MOTION}, {}, [FULL_HD]),
    "no_trigger": ({}, {}, [FULL_HD]),
    "always_on_square_capped": (
        {"always_on_motion": True},
        {
            "max_width": 1080,
            "max_height": 1080,
            "max_fps": 15,
            "reencode": False,
            "stream_audio": False,
        },
        [SQUARE, SOUND],
    ),
    "camera_that_does_not_answer": ({"motion_entity_id": MOTION}, {}, []),
}

LOOPBACK = {
    "name": "lo",
    "index": 1,
    "auto": True,
    "default": True,
    "enabled": True,
    "ipv4": [{"address": "127.0.0.1", "network_prefix": 8}],
    "ipv6": [],
}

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
def mock_source_probe():
    """Let the real probe run, unlike in the other modules."""


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir):
    return hass_tmp_config_dir


@pytest.fixture
def state_file(hass_config_dir):
    folder = Path(hass_config_dir) / ".storage"
    folder.mkdir(exist_ok=True)
    return folder / f"homekit_secure_video.{ENTRY_ID}.state"


@pytest.fixture
def drivers():
    """Collect the drivers of HAP-python that were given an accessory."""
    collected = []
    add_accessory = AccessoryDriver.add_accessory

    def collect(driver, accessory):
        collected.append(driver)
        add_accessory(driver, accessory)

    with patch.object(AccessoryDriver, "add_accessory", collect):
        yield collected


@pytest.fixture
async def publish(
    hass,
    hass_storage,
    state_file,
    tmp_path,
    drivers,
    socket_enabled,
    mock_async_zeroconf,
    unused_tcp_port_factory,
):
    """Set an entry up with only the network and the programs replaced."""
    ffmpeg = FakeFfmpeg(tmp_path)
    await async_setup_component(
        hass, "ffmpeg", {"ffmpeg": {"ffmpeg_bin": str(ffmpeg.path)}}
    )
    hass.states.async_set(MOTION, "off")
    hass.states.async_set(DOORBELL, "off")
    entries = []

    async def publish(scenario, *, version=3, **data):
        linked, options, streams = SCENARIOS[scenario]
        ffmpeg.sends(streams)
        entry = MockConfigEntry(
            domain=DOMAIN,
            entry_id=ENTRY_ID,
            title="Porch",
            unique_id=CAMERA,
            version=version,
            data={
                "camera_entity_id": CAMERA,
                "port": unused_tcp_port_factory(),
                "pairing_code": "123-45-678",
                "setup_id": "1AB2",
                **linked,
                **data,
            },
            options=options,
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(ENTRY_ID)
        assert entry.state is ConfigEntryState.LOADED
        entries.append(entry)
        return entry

    with (
        patch(
            "homeassistant.components.network.util.async_get_source_ip",
            return_value="127.0.0.1",
        ),
        patch(
            "homeassistant.components.network.async_get_adapters",
            AsyncMock(return_value=[LOOPBACK]),
        ),
        patch(
            "homeassistant.components.camera.async_get_stream_source",
            AsyncMock(return_value=SOURCE),
        ),
    ):
        yield publish
        for entry in entries:
            if entry.state is ConfigEntryState.LOADED:
                await hass.config_entries.async_unload(entry.entry_id)


def _description(driver):
    """Return what a controller reads, without the version of the integration."""
    [accessory] = json.loads(json.dumps(driver.get_accessories()))["accessories"]
    [firmware] = [
        characteristic
        for service in accessory["services"]
        for characteristic in service["characteristics"]
        if characteristic["type"] == "52"
    ]
    assert firmware.pop("value")
    return accessory


def _iid(driver, service_type, characteristic_type):
    [iid] = [
        characteristic["iid"]
        for service in driver.get_accessories()["accessories"][0]["services"]
        for characteristic in service["characteristics"]
        if service["type"] == service_type
        and characteristic["type"] == characteristic_type
    ]
    return iid


@pytest.mark.parametrize("scenario", SCENARIOS)
async def test_the_published_accessory(publish, drivers, scenario):
    await publish(scenario)

    [driver] = drivers
    assert _description(driver) == PUBLISHED[scenario]["accessory"]
    assert driver.state.accessories_hash == PUBLISHED[scenario]["hash"]


async def test_the_advertisement(publish, drivers, state_file, mock_async_zeroconf):
    state_file.write_text(json.dumps(PAIRED_STATE), encoding="utf-8")

    entry = await publish("motion_and_doorbell")

    advertised = mock_async_zeroconf.async_register_service.call_args.args[0]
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
    [driver] = drivers
    assert driver.state.pincode == b"123-45-678"
    assert [str(client) for client in driver.state.paired_clients] == [CONTROLLER]
    assert json.loads(state_file.read_text(encoding="utf-8")) == PAIRED_STATE


async def test_the_pairing_is_stored_next_to_the_entry(publish, state_file):
    assert not state_file.exists()

    await publish("motion_and_doorbell")

    stored = json.loads(state_file.read_text(encoding="utf-8"))
    assert stored.keys() >= STATE_KEYS


async def test_what_homekit_negotiated_is_stored(hass, hass_storage, publish, drivers):
    await publish("motion_and_doorbell")
    [driver] = drivers
    controller = ("192.0.2.20", 50000)

    driver.set_characteristics(
        {
            "characteristics": [
                {"aid": 1, "iid": _iid(driver, "204", "209")}
                | {"value": SELECTED_CONFIGURATION},
                {"aid": 1, "iid": _iid(driver, "204", "B0"), "value": 1},
                {"aid": 1, "iid": _iid(driver, "204", "226"), "value": 0},
                {"aid": 1, "iid": _iid(driver, "21A", "225"), "value": 0},
            ]
        },
        controller,
    )
    await hass.config_entries.async_unload(ENTRY_ID)

    stored = hass_storage[f"homekit_secure_video.{ENTRY_ID}.recording"]
    assert stored["version"] == 1
    assert stored["data"] == PUBLISHED["recording_state"]


async def test_what_homekit_negotiated_is_restored(hass_storage, publish, drivers):
    key = f"homekit_secure_video.{ENTRY_ID}.recording"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": PUBLISHED["recording_state"],
    }

    await publish("motion_and_doorbell")

    [driver] = drivers
    paths = [
        f"1.{_iid(driver, *types)}"
        for types in (("204", "209"), ("204", "B0"), ("204", "226"), ("21A", "225"))
    ]
    read = driver.get_characteristics(paths)["characteristics"]
    assert [item["value"] for item in read] == [SELECTED_CONFIGURATION, 1, 0, 0]


@pytest.mark.parametrize("version", [1, 2])
async def test_entries_of_earlier_versions_migrate(hass, publish, drivers, version):
    entry = await publish("motion_and_doorbell", version=version)

    assert entry.version == 3
    assert entry.data["setup_id"] == "1AB2"
    assert entry.data["pairing_code"] != "123-45-678"
    [driver] = drivers
    assert driver.state.pincode.decode() == entry.data["pairing_code"]
    assert _description(driver) == PUBLISHED["motion_and_doorbell"]["accessory"]


async def test_the_entities_and_the_device(hass, publish):
    entry = await publish("motion_and_doorbell")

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


async def test_the_pairing_code_is_offered_until_it_is_used(hass, publish):
    with patch(
        "homeassistant.components.persistent_notification.async_create"
    ) as create:
        await publish("motion_and_doorbell")
        await asyncio.sleep(0)

    assert "123-45-678" in create.call_args.args[1]
    assert create.call_args.kwargs["notification_id"] == f"{DOMAIN}_{ENTRY_ID}_pairing"
