import socket
from unittest.mock import patch

import pytest

from custom_components.homekit_secure_video.flows import async_find_free_port
from custom_components.homekit_secure_video.flows.port_reservation import _is_port_free

MODULE = "custom_components.homekit_secure_video.flows.port_reservation"


def test_a_port_somebody_listens_on_is_not_free(socket_enabled):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert not _is_port_free(port)

    assert _is_port_free(port)


@pytest.mark.parametrize(
    ("free", "expected"),
    [(range(21064, 21265), 21065), ([21100], 21100), ([], None), ([21265], None)],
)
async def test_the_lowest_port_no_entry_holds_is_found(
    hass, config_entry, free, expected
):
    assert config_entry.data["port"] == 21064

    with patch(f"{MODULE}._is_port_free", lambda port: port in free):
        assert await async_find_free_port(hass) == expected
