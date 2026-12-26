import pytest

from custom_components.homekit_secure_video.datastream.exceptions import (
    HomeKitSecureVideoDataStreamError,
)
from custom_components.homekit_secure_video.datastream.messages import (
    HomeKitSecureVideoDataStreamMessage,
    HomeKitSecureVideoDataStreamMessageType,
    HomeKitSecureVideoDataStreamStatus,
    decode_message,
    encode_message,
)
from custom_components.homekit_secure_video.datastream.opack import encode


def test_message_round_trips_a_request():
    message = HomeKitSecureVideoDataStreamMessage(
        message_type=HomeKitSecureVideoDataStreamMessageType.REQUEST,
        protocol="control",
        topic="hello",
        payload={},
        identifier=7,
    )

    decoded = decode_message(encode_message(message))

    assert decoded == message


def test_message_round_trips_a_response_with_a_status():
    message = HomeKitSecureVideoDataStreamMessage(
        message_type=HomeKitSecureVideoDataStreamMessageType.RESPONSE,
        protocol="dataSend",
        topic="open",
        payload={"status": 0},
        identifier=3,
        status=HomeKitSecureVideoDataStreamStatus.SUCCESS,
    )

    decoded = decode_message(encode_message(message))

    assert decoded == message


def test_message_round_trips_an_event_with_binary_payload():
    message = HomeKitSecureVideoDataStreamMessage(
        message_type=HomeKitSecureVideoDataStreamMessageType.EVENT,
        protocol="dataSend",
        topic="data",
        payload={"packets": [{"data": b"\x00\x01", "metadata": {"dataType": "x"}}]},
    )

    decoded = decode_message(encode_message(message))

    assert decoded == message


def test_message_rejects_an_empty_payload():
    with pytest.raises(HomeKitSecureVideoDataStreamError, match="empty payload"):
        decode_message(b"")


def test_message_rejects_a_header_longer_than_the_payload():
    with pytest.raises(HomeKitSecureVideoDataStreamError, match="does not fit"):
        decode_message(b"\x20\xe0")


def test_message_rejects_a_header_without_a_protocol():
    header = encode({"request": "hello"})
    payload = bytes([len(header)]) + header + encode({})

    with pytest.raises(HomeKitSecureVideoDataStreamError, match="no protocol"):
        decode_message(payload)


def test_message_rejects_a_header_without_a_topic():
    header = encode({"protocol": "control"})
    payload = bytes([len(header)]) + header + encode({})

    with pytest.raises(HomeKitSecureVideoDataStreamError, match="no event"):
        decode_message(payload)


def test_message_rejects_a_non_dictionary_body():
    header = encode({"protocol": "control", "event": "x"})
    payload = bytes([len(header)]) + header + encode([1])

    with pytest.raises(HomeKitSecureVideoDataStreamError, match="not a dictionary"):
        decode_message(payload)


def test_message_drops_an_unknown_status_code():
    header = encode({"protocol": "p", "response": "t", "id": 1, "status": 99})
    payload = bytes([len(header)]) + header + encode({})

    assert decode_message(payload).status is None
