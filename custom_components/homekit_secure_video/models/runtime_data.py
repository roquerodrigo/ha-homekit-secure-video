"""Runtime data stored on entry.runtime_data."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from ..accessory import HomeKitSecureVideoAccessoryManager
    from ..coordinators import HomeKitSecureVideoDataUpdateCoordinator


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoData:
    """What the entities, the button and the diagnostics of an entry read."""

    accessory_manager: HomeKitSecureVideoAccessoryManager
    coordinator: HomeKitSecureVideoDataUpdateCoordinator


type HomeKitSecureVideoConfigEntry = ConfigEntry[HomeKitSecureVideoData]
