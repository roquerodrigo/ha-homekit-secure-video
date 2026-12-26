"""HAP connection whose requests are handled by our own handler."""

from typing import TYPE_CHECKING

from pyhap.hap_protocol import HAPServerProtocol

from .handler import HomeKitSecureVideoHapServerHandler

if TYPE_CHECKING:
    import asyncio


class HomeKitSecureVideoHapServerProtocol(HAPServerProtocol):
    """HAP connection whose requests are handled by our own handler."""

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        """Accept the connection, and take over its requests."""
        super().connection_made(transport)
        if self.peername is not None:
            self.handler = HomeKitSecureVideoHapServerHandler(
                self.accessory_driver, self.peername
            )
