"""Binary sensor telling whether a recording is being delivered."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)

from ..entities import HomeKitSecureVideoEntity


class HomeKitSecureVideoRecordingBinarySensor(
    HomeKitSecureVideoEntity, BinarySensorEntity
):
    """Whether a recording is being delivered to the home hub right now."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:record-rec"
    _attr_translation_key = "recording"

    @property
    def unique_id(self) -> str:
        """Return the unique id of the binary sensor."""
        return f"{self.coordinator.config_entry.entry_id}_recording"

    @property
    def is_on(self) -> bool:
        """Return whether a recording is in flight."""
        return self.coordinator.data.recording
