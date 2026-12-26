"""One HomeKit Data Stream message."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..opack import OpackValue
    from .message_type import HomeKitSecureVideoDataStreamMessageType
    from .status import HomeKitSecureVideoDataStreamStatus


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoDataStreamMessage:
    """One HomeKit Data Stream message."""

    message_type: HomeKitSecureVideoDataStreamMessageType
    protocol: str
    topic: str
    payload: dict[str, OpackValue]
    identifier: int | None = None
    status: HomeKitSecureVideoDataStreamStatus | None = None
