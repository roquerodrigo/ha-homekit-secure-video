"""What HomeKit wants recorded right now."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..configuration import HomeKitSecureVideoSelectedConfiguration


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoRecordingDemand:
    """What HomeKit wants recorded right now."""

    configuration: HomeKitSecureVideoSelectedConfiguration
    with_audio: bool
