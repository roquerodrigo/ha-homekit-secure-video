import struct
from unittest.mock import MagicMock

import pytest
from pyhap import tlv
from pyhap.hap_crypto import hap_hkdf
from pyhap.util import to_base64_str

from custom_components.homekit_secure_video.accessory.hap_services import (
    HomeKitSecureVideoDataStreamTransportService,
)
from custom_components.homekit_secure_video.datastream import (
    HomeKitSecureVideoDataStreamServer,
)
from custom_components.homekit_secure_video.datastream.exceptions import (
    HomeKitSecureVideoDataStreamError,
)

from ...builders import read, write

SETUP = "Setup Data Stream Transport"
CLIENT_PEER = ("192.168.1.10", 55123)
SHARED_KEY = bytes(range(32))
CONTROLLER_SALT = bytes(range(32, 64))
DATA_STREAM_PORT = 45678


def _setup_request(
    command: bytes = b"\x00",
    transport: bytes = b"\x00",
    salt: bytes = CONTROLLER_SALT,
) -> str:
    return to_base64_str(
        tlv.encode(b"\x01", command, b"\x02", transport, b"\x03", salt)
    )


def _derive_key(client_address, salt, info):
    """Derive a key like the driver does for the one controller it knows."""
    return hap_hkdf(SHARED_KEY, salt, info) if client_address == CLIENT_PEER else None


@pytest.fixture
def data_stream_server():
    server = MagicMock(spec=HomeKitSecureVideoDataStreamServer)
    server.prepare_session.return_value = DATA_STREAM_PORT
    return server


@pytest.fixture
def transport_service(data_stream_server):
    return HomeKitSecureVideoDataStreamTransportService(data_stream_server, _derive_key)


def test_setup_write_answers_with_the_port_and_our_half_of_the_salt(
    transport_service, data_stream_server
):
    answer, _readable = transport_service.handle_setup_write(
        _setup_request(), CLIENT_PEER
    )
    response = tlv.decode(answer, from_base64=True)

    [keys] = data_stream_server.prepare_session.call_args.args
    assert response[b"\x01"] == b"\x00"
    assert tlv.decode(response[b"\x02"])[b"\x01"] == struct.pack("<H", DATA_STREAM_PORT)
    assert response[b"\x03"] == keys.accessory_key_salt


def test_setup_write_derives_the_keys_from_the_session_of_the_controller(
    transport_service, data_stream_server
):
    transport_service.handle_setup_write(_setup_request(), CLIENT_PEER)

    [keys] = data_stream_server.prepare_session.call_args.args
    salt = CONTROLLER_SALT + keys.accessory_key_salt
    assert keys.accessory_to_controller == hap_hkdf(
        SHARED_KEY, salt, b"HDS-Read-Encryption-Key"
    )
    assert keys.controller_to_accessory == hap_hkdf(
        SHARED_KEY, salt, b"HDS-Write-Encryption-Key"
    )


def test_readable_value_hides_the_accessory_key_salt(transport_service):
    answer = write(transport_service.service, SETUP, _setup_request(), CLIENT_PEER)

    assert b"\x03" in tlv.decode(answer, from_base64=True)
    left_behind = read(transport_service.service, SETUP)
    assert b"\x03" not in tlv.decode(left_behind, from_base64=True)


def test_setup_write_rejects_an_unknown_command(transport_service):
    with pytest.raises(HomeKitSecureVideoDataStreamError, match="unsupported command"):
        transport_service.handle_setup_write(
            _setup_request(command=b"\x01"), CLIENT_PEER
        )


def test_setup_write_rejects_an_unknown_transport(transport_service):
    with pytest.raises(
        HomeKitSecureVideoDataStreamError, match="unsupported transport"
    ):
        transport_service.handle_setup_write(
            _setup_request(transport=b"\x01"), CLIENT_PEER
        )


def test_setup_write_rejects_a_short_salt(transport_service):
    with pytest.raises(HomeKitSecureVideoDataStreamError, match="key salt"):
        transport_service.handle_setup_write(
            _setup_request(salt=b"\x00" * 16), CLIENT_PEER
        )


@pytest.mark.parametrize("client_address", [("192.168.1.10", 1), None])
def test_setup_write_rejects_an_unknown_hap_session(transport_service, client_address):
    with pytest.raises(HomeKitSecureVideoDataStreamError, match="no HAP session"):
        transport_service.handle_setup_write(_setup_request(), client_address)
