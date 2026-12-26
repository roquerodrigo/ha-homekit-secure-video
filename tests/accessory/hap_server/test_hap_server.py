"""The HAP server, over real connections to loopback."""

import asyncio
from unittest.mock import MagicMock

import pytest
from pyhap.accessory import Accessory
from pyhap.hap_crypto import hap_hkdf

from custom_components.homekit_secure_video.accessory.driver import (
    HomeKitSecureVideoAccessoryDriver,
)
from custom_components.homekit_secure_video.accessory.hap_server.handler import (
    HomeKitSecureVideoHapServerHandler,
)

from ...installation import eventually

SHARED_KEY = b"\x11" * 32


@pytest.fixture
async def driver(hass, tmp_path, socket_enabled):
    driver = HomeKitSecureVideoAccessoryDriver(
        lambda: None,
        address="127.0.0.1",
        port=0,
        persist_file=str(tmp_path / "accessory.state"),
        loop=hass.loop,
    )
    driver.add_accessory(Accessory(driver, "Test"))
    driver.http_server._addr_port = ("127.0.0.1", 0)
    await driver.http_server.async_start(hass.loop)
    yield driver
    driver.http_server.async_stop()


async def _connect(driver):
    port = driver.http_server.server.sockets[0].getsockname()[1]
    return await asyncio.open_connection("127.0.0.1", port)


async def test_an_unverified_pairing_request_gets_an_authentication_error(driver):
    """HAP-python fails on it, and iOS then gives up on adding the home hub."""
    reader, writer = await _connect(driver)

    writer.write(
        b"POST /pairings HTTP/1.1\r\nHost: camera\r\n"
        b"Content-Type: application/pairing+tlv8\r\nContent-Length: 3\r\n\r\n"
        b"\x00\x01\x03"
    )
    async with asyncio.timeout(5):
        answer = await reader.readuntil(b"\r\n\r\n")
        body = await reader.readexactly(6)

    assert answer.startswith(b"HTTP/1.1 200")
    # State M2, error 2: authentication.
    assert body == b"\x06\x01\x02\x07\x01\x02"
    writer.close()


def test_a_verified_pairing_request_reaches_hap_python(hass, monkeypatch):
    handle_pairings = MagicMock()
    monkeypatch.setattr(
        "pyhap.hap_handler.HAPServerHandler.handle_pairings", handle_pairings
    )
    handler = HomeKitSecureVideoHapServerHandler(MagicMock(), ("192.0.2.20", 50000))
    handler.client_uuid = "4b1d2c3a-0000-4000-8000-000000000001"

    handler.handle_pairings()

    handle_pairings.assert_called_once()


async def test_the_keys_of_a_session_end_with_its_connection(driver):
    _, writer = await _connect(driver)
    await eventually(lambda: driver.http_server.connections)
    [(peer, connection)] = driver.http_server.connections.items()
    assert driver.derive_session_key(peer, b"salt", b"info") is None

    response = MagicMock(
        shared_key=SHARED_KEY, task=None, pairing_changed=False, headers=[], body=b""
    )
    response.status_code, response.reason = 200, "OK"
    connection.conn = MagicMock()
    connection.conn.send.return_value = b""
    connection._process_response(response)

    assert driver.derive_session_key(peer, b"salt", b"info") == hap_hkdf(
        SHARED_KEY, b"salt", b"info"
    )

    writer.close()
    await eventually(lambda: not driver.http_server.connections)
    assert driver.derive_session_key(peer, b"salt", b"info") is None
