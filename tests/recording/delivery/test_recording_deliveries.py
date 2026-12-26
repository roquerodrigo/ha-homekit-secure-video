from unittest.mock import MagicMock

import pytest

from custom_components.homekit_secure_video.datastream import (
    HomeKitSecureVideoDataStreamServer,
)
from custom_components.homekit_secure_video.datastream.messages import (
    HomeKitSecureVideoDataStreamCloseReason,
    HomeKitSecureVideoDataStreamMessage,
    HomeKitSecureVideoDataStreamMessageType,
    HomeKitSecureVideoDataStreamStatus,
)
from custom_components.homekit_secure_video.recording.delivery import (
    HomeKitSecureVideoRecordingDeliveries,
)

from ...builders import create_task

REASONS = HomeKitSecureVideoDataStreamCloseReason


class Hub:
    """What the recordings depend on, and what the hub does to them."""

    def __init__(self):
        self.is_allowed = True
        self.is_configured = True
        self.changes = []
        self.recorder = MagicMock(
            is_running=True, initialization_segment=None, prebuffered_fragments=()
        )
        self.connection = MagicMock()
        self.server = HomeKitSecureVideoDataStreamServer()
        self.deliveries = HomeKitSecureVideoRecordingDeliveries(
            self.server,
            self.recorder,
            is_allowed=lambda: self.is_allowed,
            is_configured=lambda: self.is_configured,
            create_task=create_task,
            changed=lambda: self.changes.append(self.deliveries.is_in_flight),
        )

    def send(self, topic, payload, *, identifier=None, connection=None):
        self.server.async_handle_message(
            connection or self.connection,
            HomeKitSecureVideoDataStreamMessage(
                message_type=HomeKitSecureVideoDataStreamMessageType.REQUEST,
                protocol="dataSend",
                topic=topic,
                payload=payload,
                identifier=identifier,
            ),
        )

    def open(self, stream_id=42, **overrides):
        payload = {
            "streamId": stream_id,
            "target": "controller",
            "type": "ipcamera.recording",
            **overrides,
        }
        self.send("open", payload, identifier=7)

    @property
    def rejection(self):
        protocol, topic, identifier, status, payload = (
            self.connection.send_response.call_args.args
        )
        assert (protocol, topic, identifier) == ("dataSend", "open", 7)
        assert status == HomeKitSecureVideoDataStreamStatus.PROTOCOL_SPECIFIC_ERROR
        return payload["status"]


@pytest.fixture
async def hub():
    hub = Hub()
    yield hub
    await hub.deliveries.async_stop()


async def test_an_open_request_starts_a_recording(hub):
    hub.open()

    assert hub.deliveries.is_in_flight
    assert hub.deliveries.started == 1
    assert hub.changes == [True]


@pytest.mark.parametrize(
    ("prepare", "reason"),
    [
        (lambda hub: setattr(hub, "is_allowed", False), REASONS.NOT_ALLOWED),
        (
            lambda hub: setattr(hub, "is_configured", False),
            REASONS.INVALID_CONFIGURATION,
        ),
        (
            lambda hub: setattr(hub.recorder, "is_running", False),
            REASONS.INVALID_CONFIGURATION,
        ),
    ],
)
async def test_a_request_that_cannot_be_served_is_rejected(hub, prepare, reason):
    prepare(hub)

    hub.open()

    assert hub.rejection == reason
    assert not hub.deliveries.is_in_flight
    assert hub.deliveries.started == 0


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"target": "accessory"}, REASONS.UNEXPECTED_FAILURE),
        ({"type": "audio"}, REASONS.UNEXPECTED_FAILURE),
        ({"streamId": "42"}, REASONS.BAD_DATA),
    ],
)
async def test_a_request_for_something_else_is_rejected(hub, overrides, reason):
    hub.open(**overrides)

    assert hub.rejection == reason


async def test_a_second_recording_is_rejected_as_busy(hub):
    hub.open()
    hub.open(stream_id=43)

    assert hub.rejection == REASONS.BUSY
    assert hub.deliveries.started == 1


async def test_the_hub_acknowledging_ends_the_recording(hub):
    hub.open()

    hub.send("ack", {"streamId": 42, "endOfStream": True})

    assert not hub.deliveries.is_in_flight
    assert hub.changes == [True, False]


@pytest.mark.parametrize(
    ("stream_id", "is_in_flight"), [(42, False), (99, True)], ids=["ours", "another"]
)
async def test_the_hub_closes_the_recording_it_names(hub, stream_id, is_in_flight):
    hub.open()

    hub.send("close", {"streamId": stream_id, "reason": 0})

    assert hub.deliveries.is_in_flight is is_in_flight


async def test_a_lost_connection_releases_the_recording(hub):
    hub.server.async_add_connection(hub.connection)
    another = MagicMock()
    hub.server.async_add_connection(another)
    hub.open()

    hub.server.async_remove_connection(another)
    assert hub.deliveries.is_in_flight

    hub.server.async_remove_connection(hub.connection)
    assert not hub.deliveries.is_in_flight


async def test_a_recording_that_is_not_allowed_any_more_is_closed(hub):
    hub.open()

    hub.deliveries.abort()

    assert not hub.deliveries.is_in_flight
    assert hub.connection.send_event.call_args.args[1:] == (
        "close",
        {"streamId": 42, "reason": REASONS.NOT_ALLOWED},
    )
    hub.deliveries.abort()
    assert hub.changes == [True, False]


@pytest.mark.parametrize(
    ("segments", "is_stamped"),
    [
        ([(b"moof", False)], True),
        ([(b"ftyp", True), (b"", False)], False),
        ([], False),
    ],
    ids=["footage", "initialization", "nothing"],
)
async def test_only_a_recording_with_footage_is_stamped(hub, segments, is_stamped):
    hub.open()
    for payload, is_initialization in segments:
        hub.deliveries._session._send_segment(
            payload, is_initialization=is_initialization, is_last=False
        )

    hub.deliveries.abort()

    assert (hub.deliveries.last_recording is not None) is is_stamped
    assert hub.deliveries.last_statistics == {
        "fragments_sent": len(segments),
        "bytes_sent": sum(len(payload) for payload, _ in segments),
    }
