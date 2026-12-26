"""Image platform for homekit_secure_video."""

from typing import TYPE_CHECKING

from .pairing_qr_code_image import HomeKitSecureVideoPairingQrCodeImage

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import HomeKitSecureVideoConfigEntry

# Nothing is polled and nothing is sent, so there is nothing to limit.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the image platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            HomeKitSecureVideoPairingQrCodeImage(hass, coordinator),
        ]
    )
