"""What a paired controller gets over its encrypted connection to the camera."""

import asyncio
import json
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from homeassistant.components.camera import Image
from pyhap import tlv
from pyhap.util import to_base64_str

from . import live_view_requests
from .hap_connection import CONTROLLER
from .installation import DOORBELL, MOTION, SCENARIOS, eventually
from .test_compatibility import PUBLISHED, SELECTED_CONFIGURATION

RECORDING_ACTIVE = ("204", "B0")
SELECTED = ("204", "209")
RECORDING_AUDIO = ("204", "226")
CAMERA_ACTIVE = ("21A", "21B")
PERIODIC_SNAPSHOTS = ("21A", "225")
MOTION_DETECTED = ("85", "22")
MOTION_ACTIVE = ("85", "75")
DOORBELL_PRESSED = ("121", "73")
ENDPOINTS = ("110", "118")
SELECTED_STREAM = ("110", "117")
STREAMING_STATUS = ("110", "120")
SETUP_DATA_STREAM = ("129", "131")

CALL_FAILED = -70402
AVAILABLE = "AQEA"
STREAMING = "AQEB"


def _setup_request(salt):
    return to_base64_str(tlv.encode(b"\x01", b"\x00", b"\x02", b"\x00", b"\x03", salt))


async def _subscribe(connection, *characteristics):
    status, _ = await connection.write(
        *((types, {"ev": True}) for types in characteristics)
    )
    assert status == 204


async def _event(connection, types):
    """Wait for the event of a characteristic and return its value."""
    iid = connection.characteristic(*types)["iid"]

    def received():
        return [event["value"] for event in connection.events if event["iid"] == iid]

    await eventually(received)
    values = received()
    connection.events.clear()
    assert len(values) == 1
    return values[0]


async def _value(connection, types):
    status, answer = await connection.read(types)
    assert status == 200
    return answer[types]["value"]


async def _streaming_status(connection, expected, slot=0):
    """Read the status of a live view slot until it is the expected one."""
    async with asyncio.timeout(5):
        while await _value(connection, (*STREAMING_STATUS, slot)) != expected:
            await asyncio.sleep(0.01)


@pytest.mark.parametrize("scenario", SCENARIOS)
async def test_the_whole_accessory(connect, scenario):
    connection = await connect(scenario)

    accessory = connection.accessory
    assert connection.characteristic("3E", "52").pop("value")
    assert accessory == PUBLISHED[scenario]["accessory"]


async def test_choosing_a_recording_configuration(connect):
    hub, phone = await connect(), await connect()
    await _subscribe(phone, SELECTED)

    # A read that succeeded with nothing would keep a hub from ever choosing.
    status, answer = await hub.read(SELECTED, RECORDING_ACTIVE)
    assert status == 207
    assert answer[SELECTED]["status"] == CALL_FAILED
    assert "value" not in answer[SELECTED]
    assert answer[RECORDING_ACTIVE]["value"] == 0

    assert await hub.write((SELECTED, {"value": SELECTED_CONFIGURATION})) == (204, [])

    assert await _value(hub, SELECTED) == SELECTED_CONFIGURATION
    assert await _value(phone, SELECTED) == SELECTED_CONFIGURATION
    assert await _event(phone, SELECTED) == SELECTED_CONFIGURATION


async def test_turning_recording_on_and_off(hass, installation, connect):
    hub, phone = await connect(), await connect()
    await _subscribe(phone, RECORDING_ACTIVE)
    await _subscribe(hub, RECORDING_ACTIVE)
    mode = "sensor.porch_homekit_camera_mode"

    status, _ = await hub.write(
        (SELECTED, {"value": SELECTED_CONFIGURATION}),
        (RECORDING_ACTIVE, {"value": 1}),
        (RECORDING_AUDIO, {"value": 0}),
    )
    assert status == 204
    assert await _event(phone, RECORDING_ACTIVE) == 1
    # Whoever wrote is not told, although it subscribed.
    assert await _value(hub, RECORDING_ACTIVE) == 1
    assert hub.events == []
    await eventually(lambda: installation.ffmpeg.running)
    assert hass.states.get(mode).state == "stream_and_record"
    assert await _value(phone, RECORDING_AUDIO) == 0

    assert await hub.write((RECORDING_ACTIVE, {"value": 0})) == (204, [])
    assert await _event(phone, RECORDING_ACTIVE) == 0
    await eventually(lambda: not installation.ffmpeg.running)
    assert hass.states.get(mode).state == "detect_activity"
    assert await _value(hub, RECORDING_ACTIVE) == 0
    assert hub.events == []

    await phone.write((RECORDING_ACTIVE, {"value": 1}))
    assert await _event(hub, RECORDING_ACTIVE) == 1


async def test_turning_the_camera_off_with_a_prepared_write(hass, connect):
    hub, phone = await connect(), await connect()
    await _subscribe(phone, CAMERA_ACTIVE, MOTION_ACTIVE)

    status, answer = await hub.request("PUT", "/prepare", {"ttl": 2500, "pid": 11})
    assert (status, json.loads(answer)) == (200, {"status": 0})
    written = await hub.write(
        (CAMERA_ACTIVE, {"value": 0}), (PERIODIC_SNAPSHOTS, {"value": 0}), pid=11
    )

    assert written == (204, [])
    await eventually(lambda: len(phone.events) == 2)
    assert {event["value"] for event in phone.events} == {0}
    assert await _value(phone, MOTION_ACTIVE) in (0, False)
    assert hass.states.get("sensor.porch_homekit_camera_mode").state == "off"


async def test_a_live_view(installation, connect):
    phone, other = await connect(), await connect()
    session = uuid4()

    status, _ = await phone.write(
        (ENDPOINTS, {"value": live_view_requests.endpoints(session)})
    )
    assert status == 204
    endpoints = tlv.decode(await _value(phone, ENDPOINTS), from_base64=True)
    assert endpoints[b"\x01"] == session.bytes
    assert endpoints[b"\x02"] == b"\x00"
    assert endpoints[b"\x04"][-14:] == live_view_requests.SRTP_SALT

    status, _ = await phone.write(
        (SELECTED_STREAM, {"value": live_view_requests.start(session)})
    )
    assert status == 204
    await eventually(lambda: installation.ffmpeg.running)
    view = installation.ffmpeg.running
    await _streaming_status(other, STREAMING)

    status, _ = await phone.write(
        (SELECTED_STREAM, {"value": live_view_requests.reconfigure(session)})
    )
    assert status == 204
    assert await _value(other, STREAMING_STATUS) == STREAMING
    assert installation.ffmpeg.running == view

    status, _ = await phone.write(
        (SELECTED_STREAM, {"value": live_view_requests.stop(session)})
    )
    assert status == 204
    await eventually(lambda: not installation.ffmpeg.running)
    await _streaming_status(other, AVAILABLE)


@pytest.mark.parametrize("slot", [0, 2])
async def test_a_live_view_that_ends_on_its_own_frees_its_slot(
    installation, connect, slot
):
    phone, other = await connect(), await connect()
    await _subscribe(other, *((*STREAMING_STATUS, position) for position in range(4)))
    session = uuid4()
    await phone.write(
        ((*ENDPOINTS, slot), {"value": live_view_requests.endpoints(session)})
    )
    await phone.write(
        ((*SELECTED_STREAM, slot), {"value": live_view_requests.start(session)})
    )
    await _streaming_status(other, STREAMING, slot)

    await eventually(lambda: installation.ffmpeg.running)
    [process] = installation.ffmpeg.running
    installation.ffmpeg.kill(process)

    # The event says so by itself: nothing reads the slot in between.
    assert await _event(other, (*STREAMING_STATUS, slot)) == AVAILABLE
    await _streaming_status(other, AVAILABLE, slot)


async def test_a_snapshot(connect):
    phone = await connect()

    with patch(
        "homeassistant.components.camera.async_get_image",
        AsyncMock(return_value=Image("image/jpeg", b"\xff\xd8 picture")),
    ) as get_image:
        status, body = await phone.request(
            "POST",
            "/resource",
            {"resource-type": "image", "image-width": 640, "image-height": 360},
        )

    assert (status, body) == (200, b"\xff\xd8 picture")
    assert get_image.await_args.kwargs == {"width": 640, "height": 360}


async def test_the_answer_to_a_data_stream_setup_is_not_shared(connect):
    hub, other = await connect(), await connect()

    status, [refused] = await hub.write(
        (SETUP_DATA_STREAM, {"value": _setup_request(b"short"), "r": True})
    )
    assert (status, refused["status"]) == (207, CALL_FAILED)
    assert await _value(other, SETUP_DATA_STREAM) == ""

    status, [answered] = await hub.write(
        (SETUP_DATA_STREAM, {"value": _setup_request(bytes(32)), "r": True})
    )
    assert (status, answered["status"]) == (207, 0)
    answer = tlv.decode(answered["value"], from_base64=True)
    shared = tlv.decode(await _value(other, SETUP_DATA_STREAM), from_base64=True)
    assert len(answer.pop(b"\x03")) == 32
    assert shared == answer


async def test_adding_and_removing_controllers(hass, installation, connect):
    phone = await connect()
    state = installation.driver.state
    paired = "binary_sensor.porch_paired"
    [guest] = (client for client in state.paired_clients if str(client) != CONTROLLER)
    name = str(guest).upper().encode()

    removed = await phone.pairings(b"\x00", b"\x04", b"\x01", name)
    assert removed == {b"\x06": b"\x02"}
    assert [str(client) for client in state.paired_clients] == [CONTROLLER]

    added = await phone.pairings(
        b"\x00", b"\x03", b"\x01", name, b"\x03", bytes(32), b"\x0b", b"\x01"
    )
    assert added == {b"\x06": b"\x02"}
    assert state.paired_clients[guest] == bytes(32)
    assert state.is_admin(guest)

    for client in (name, CONTROLLER.upper().encode()):
        assert hass.states.get(paired).state == "on"
        await phone.pairings(b"\x00", b"\x04", b"\x01", client)
    await hass.async_block_till_done()
    assert hass.states.get(paired).state == "off"
    assert not state.paired


async def test_the_sensors_reach_a_subscribed_controller(hass, connect):
    subscribed, silent = await connect(), await connect()
    await _subscribe(subscribed, MOTION_DETECTED, DOORBELL_PRESSED)

    hass.states.async_set(MOTION, "on")
    assert await _event(subscribed, MOTION_DETECTED) in (1, True)
    hass.states.async_set(DOORBELL, "on")
    assert await _event(subscribed, DOORBELL_PRESSED) == 0

    await subscribed.write((MOTION_DETECTED, {"ev": False}))
    hass.states.async_set(MOTION, "off")
    hass.states.async_set(DOORBELL, "off")
    hass.states.async_set(DOORBELL, "on")
    assert await _event(subscribed, DOORBELL_PRESSED) == 0
    assert silent.events == []
