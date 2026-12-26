"""HAP server whose connections use our own handler."""

from typing import TYPE_CHECKING

from pyhap.hap_server import HAPServer

from .protocol import HomeKitSecureVideoHapServerProtocol

if TYPE_CHECKING:
    import asyncio


class HomeKitSecureVideoHapServer(HAPServer):
    """HAP server whose connections use our own handler."""

    async def async_start(self, loop: asyncio.AbstractEventLoop) -> None:
        """Listen for HAP connections."""
        self.loop = loop
        self.server = await loop.create_server(
            lambda: HomeKitSecureVideoHapServerProtocol(
                loop, self.connections, self.accessory_handler
            ),
            self._addr_port[0],
            self._addr_port[1],
        )
        self.async_cleanup_connections()
