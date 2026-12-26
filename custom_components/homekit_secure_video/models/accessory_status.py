"""Status of the published HomeKit accessory."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoAccessoryStatus:
    """Status of the published HomeKit accessory; empty while there is none."""

    pairing_code: str = field(default="", repr=False)
    setup_uri: str = field(default="", repr=False)
    paired: bool = False
    streaming: bool = False
    recording: bool = False
    camera_mode: str | None = None
    last_recording: datetime | None = None
