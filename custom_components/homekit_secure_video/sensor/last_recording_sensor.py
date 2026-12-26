"""Sensor exposing when the last recording was delivered."""

from typing import TYPE_CHECKING

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from ..entities import HomeKitSecureVideoEntity

if TYPE_CHECKING:
    from datetime import datetime


class HomeKitSecureVideoLastRecordingSensor(HomeKitSecureVideoEntity, SensorEntity):
    """When the last recording finished being delivered to the home hub."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:history"
    _attr_translation_key = "last_recording"

    @property
    def unique_id(self) -> str:
        """Return the unique id of the sensor."""
        return f"{self.coordinator.config_entry.entry_id}_last_recording"

    @property
    def native_value(self) -> datetime | None:
        """Return the moment the last recording ended, if there was one."""
        return self.coordinator.data.last_recording
