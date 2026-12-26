"""Status of the published accessory, for the entities."""

from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from ..const import DOMAIN, LOGGER
from ..models import HomeKitSecureVideoAccessoryStatus

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..accessory import HomeKitSecureVideoAccessoryManager
    from ..models import HomeKitSecureVideoConfigEntry


class HomeKitSecureVideoDataUpdateCoordinator(
    DataUpdateCoordinator[HomeKitSecureVideoAccessoryStatus]
):
    """
    Status of the published accessory, for the entities.

    Nothing is polled: the accessory is local and pushes its own changes. What the
    coordinator gives the entities is the subscription, and one value that all of
    them read.
    """

    config_entry: HomeKitSecureVideoConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: HomeKitSecureVideoConfigEntry,
        accessory_manager: HomeKitSecureVideoAccessoryManager,
    ) -> None:
        """Take the accessory to follow."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            name=DOMAIN,
            update_interval=None,
            always_update=False,
            config_entry=config_entry,
        )
        self._accessory_manager = accessory_manager

    async def _async_update_data(self) -> HomeKitSecureVideoAccessoryStatus:
        """Read the current status straight from the accessory."""
        return self._accessory_manager.status

    @callback
    def async_handle_status_change(self) -> None:
        """Publish a status change pushed by the accessory."""
        self.async_set_updated_data(self._accessory_manager.status)
