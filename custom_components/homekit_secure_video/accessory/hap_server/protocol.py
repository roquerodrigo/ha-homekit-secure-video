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
        # The handler HAP-python created already knows its connection, in whichever
        # way its version tells them apart, so it becomes ours instead of being
        # replaced: ours only overrides a method.
        self.handler.__class__ = HomeKitSecureVideoHapServerHandler
