"""A home hub that records, from the negotiation to the last fragment."""

import asyncio
import struct
from functools import partial

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from pyhap import tlv
from pyhap.hap_crypto import hap_hkdf
from pyhap.util import to_base64_str

from custom_components.homekit_secure_video.datastream.messages import (
    HomeKitSecureVideoDataStreamMessage,
    HomeKitSecureVideoDataStreamMessageType,
)
from custom_components.homekit_secure_video.datastream.sessions import (
    HomeKitSecureVideoDataStreamSessionKeys,
)

from .data_stream_controller import DataStreamController
from .installation import MOTION, eventually
from .test_compatibility import SELECTED_CONFIGURATION

SETUP_DATA_STREAM = ("129", "131")
SELECTED = ("204", "209")
RECORDING_ACTIVE = ("204", "B0")
CONTROLLER_SALT = bytes(range(32, 64))
FOOTAGE = b"footage"


async def _open_data_stream(connection):
    """Negotiate a data stream over HAP and connect to it, like a hub does."""
    request = tlv.encode(b"\x01", b"\x00", b"\x02", b"\x00", b"\x03", CONTROLLER_SALT)
    status, [written] = await connection.write(
        (SETUP_DATA_STREAM, {"value": to_base64_str(request), "r": True})
    )
    assert (status, written["status"]) == (207, 0)
    answer = tlv.decode(written["value"], from_base64=True)
    assert answer[b"\x01"] == b"\x00"
    [port] = struct.unpack("<H", tlv.decode(answer[b"\x02"])[b"\x01"])
    derive = partial(hap_hkdf, connection.shared_key, CONTROLLER_SALT + answer[b"\x03"])
    hub = DataStreamController(
        HomeKitSecureVideoDataStreamSessionKeys(
            accessory_to_controller=derive(b"HDS-Read-Encryption-Key"),
            controller_to_accessory=derive(b"HDS-Write-Encryption-Key"),
            accessory_key_salt=answer[b"\x03"],
        )
    )
    await hub.async_connect(port)
    await _request(hub, "control", "hello", {})
    return hub


async def _request(hub, protocol, topic, payload):
    await hub.async_send(
        HomeKitSecureVideoDataStreamMessage(
            message_type=HomeKitSecureVideoDataStreamMessageType.REQUEST,
            protocol=protocol,
            topic=topic,
            payload=payload,
            identifier=1,
        )
    )
    async with asyncio.timeout(5):
        response = await hub.async_receive()
    assert (response.topic, response.status) == (topic, 0)


async def _record(hass, installation, connect):
    """Negotiate, wait for the prebuffer and open a recording; return the hub."""
    connection = await connect()
    status, _ = await connection.write(
        (SELECTED, {"value": SELECTED_CONFIGURATION}), (RECORDING_ACTIVE, {"value": 1})
    )
    assert status == 204
    manager = installation.entry.runtime_data.accessory_manager
    recorder = manager._accessory.recording._recorder
    await eventually(lambda: len(recorder.prebuffered_fragments) == 3)
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()

    hub = await _open_data_stream(connection)
    await _request(
        hub,
        "dataSend",
        "open",
        {"streamId": 9, "target": "controller", "type": "ipcamera.recording"},
    )
    return hub


async def test_a_hub_records_the_camera(hass, installation, connect):
    hub = await _record(hass, installation, connect)
    manager = installation.entry.runtime_data.accessory_manager
    packets = []
    async with asyncio.timeout(5):
        while len(packets) < 6:
            event = await hub.async_receive()
            assert (event.topic, event.payload["streamId"]) == ("data", 9)
            packets.extend(event.payload["packets"])

    kinds = [packet["metadata"]["dataType"] for packet in packets]
    assert kinds == ["mediaInitialization"] + ["mediaFragment"] * 5
    assert packets[0]["data"].endswith(b"moovx")
    assert all(packet["data"].endswith(FOOTAGE) for packet in packets[1:])
    assert hass.states.get("binary_sensor.porch_recording").state == "on"

    await hub.async_send(
        HomeKitSecureVideoDataStreamMessage(
            message_type=HomeKitSecureVideoDataStreamMessageType.EVENT,
            protocol="dataSend",
            topic="close",
            payload={"streamId": 9, "reason": 0},
        )
    )
    await eventually(lambda: manager.status.last_recording is not None)
    await hass.async_block_till_done()
    await hub.async_close()

    assert hass.states.get("binary_sensor.porch_recording").state == "off"
    assert hass.states.get("sensor.porch_last_recording").state != "unknown"


@pytest.mark.parametrize("is_in_flight", [True, False])
async def test_stopping_home_assistant_changes_no_state(
    hass, installation, connect, is_in_flight
):
    if is_in_flight:
        await _record(hass, installation, connect)
    else:
        await installation.publish()
    await hass.async_block_till_done()
    before = {state.entity_id: state for state in hass.states.async_all()}
    assert "image.porch_pairing_qr_code" in before

    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()

    assert installation.listening == []
    assert {state.entity_id: state for state in hass.states.async_all()} == before
