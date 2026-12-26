"""Button that drops every pairing of the accessory."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory

from ..entities import HomeKitSecureVideoEntity


class HomeKitSecureVideoResetPairingButton(HomeKitSecureVideoEntity, ButtonEntity):
    """Drop every pairing and publish the accessory again, ready to pair."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:restore"
    _attr_translation_key = "reset_pairing"

    @property
    def unique_id(self) -> str:
        """Return the unique id of the button."""
        return f"{self.coordinator.config_entry.entry_id}_reset_pairing"

    async def async_press(self) -> None:
        """Reset the pairing of the accessory."""
        accessory_manager = self.coordinator.config_entry.runtime_data.accessory_manager
        await accessory_manager.async_reset_pairing()
