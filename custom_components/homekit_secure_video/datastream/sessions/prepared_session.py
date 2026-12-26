"""A data stream session negotiated over HAP, waiting for its TCP connection."""

import asyncio
from typing import TYPE_CHECKING

from ..constants import CONNECT_TIMEOUT_SECONDS

if TYPE_CHECKING:
    from collections.abc import Callable

    from .session_keys import HomeKitSecureVideoDataStreamSessionKeys


class HomeKitSecureVideoPreparedDataStreamSession:
    """A data stream session negotiated over HAP, waiting for its TCP connection."""

    def __init__(
        self,
        keys: HomeKitSecureVideoDataStreamSessionKeys,
        expired: Callable[[HomeKitSecureVideoPreparedDataStreamSession], None],
    ) -> None:
        """Start waiting for the connection, and give up when nobody connects."""
        self.keys = keys
        self._expiry = asyncio.get_running_loop().call_later(
            CONNECT_TIMEOUT_SECONDS, expired, self
        )

    def cancel_expiry(self) -> None:
        """Stop the timer that discards this session when nobody connects."""
        self._expiry.cancel()
