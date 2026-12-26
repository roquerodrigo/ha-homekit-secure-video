"""Sensor platform for homekit_secure_video."""

from typing import TYPE_CHECKING

from .camera_mode_sensor import HomeKitSecureVideoCameraModeSensor
from .last_recording_sensor import HomeKitSecureVideoLastRecordingSensor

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
    """Set up the sensor platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            HomeKitSecureVideoCameraModeSensor(coordinator),
            HomeKitSecureVideoLastRecordingSensor(coordinator),
        ]
    )
