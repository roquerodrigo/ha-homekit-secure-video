"""Button platform for homekit_secure_video."""

from typing import TYPE_CHECKING

from .reset_pairing_button import HomeKitSecureVideoResetPairingButton

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import HomeKitSecureVideoConfigEntry

# Publishing the accessory again is heavy, so one at a time.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: HomeKitSecureVideoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the button platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            HomeKitSecureVideoResetPairingButton(coordinator),
        ]
    )
