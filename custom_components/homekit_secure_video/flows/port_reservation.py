"""Finds a port for the accessory of a new entry."""

import socket
from typing import TYPE_CHECKING

from homeassistant.const import CONF_PORT

from ..const import DOMAIN, FIRST_HAP_PORT, LAST_HAP_PORT

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def async_find_free_port(hass: HomeAssistant) -> int | None:
    """Return the lowest HAP port not taken by another entry."""
    taken = {
        entry.data[CONF_PORT]
        for entry in hass.config_entries.async_entries(DOMAIN)
        if CONF_PORT in entry.data
    }
    for port in range(FIRST_HAP_PORT, LAST_HAP_PORT + 1):
        if port in taken:
            continue
        if await hass.async_add_executor_job(_is_port_free, port):
            return port
    return None


def _is_port_free(port: int) -> bool:
    """Return whether the given TCP port can be bound right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as test_socket:
        test_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            test_socket.bind(("", port))
        except OSError:
            return False
    return True
