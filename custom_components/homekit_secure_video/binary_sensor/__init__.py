"""Binary sensor platform for homekit_secure_video."""

from typing import TYPE_CHECKING

from .paired_binary_sensor import HomeKitSecureVideoPairedBinarySensor
from .recording_binary_sensor import HomeKitSecureVideoRecordingBinarySensor

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import HomeKitSecureVideoConfigEntry

# Nothing is polled and nothing is sent, so there is nothing to limit.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: HomeKitSecureVideoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensor platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            HomeKitSecureVideoPairedBinarySensor(coordinator),
            HomeKitSecureVideoRecordingBinarySensor(coordinator),
        ]
    )
