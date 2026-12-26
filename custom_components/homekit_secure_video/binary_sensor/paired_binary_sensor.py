"""Binary sensor telling whether the accessory is paired."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory

from ..entities import HomeKitSecureVideoEntity


class HomeKitSecureVideoPairedBinarySensor(
    HomeKitSecureVideoEntity, BinarySensorEntity
):
    """Whether a HomeKit controller is paired with the accessory."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:link-variant"
    _attr_translation_key = "paired"

    @property
    def unique_id(self) -> str:
        """Return the unique id of the binary sensor."""
        return f"{self.coordinator.config_entry.entry_id}_paired"

    @property
    def is_on(self) -> bool:
        """Return whether the accessory is paired."""
        return self.coordinator.data.paired
