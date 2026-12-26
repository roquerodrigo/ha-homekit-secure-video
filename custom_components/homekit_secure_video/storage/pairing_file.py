"""The file HAP-python keeps the pairing of one accessory in."""

from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.helpers.storage import STORAGE_DIR

from ..const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


def pairing_file(hass: HomeAssistant, entry_id: str) -> Path:
    """Return the path of the file, next to the other storage of Home Assistant."""
    return Path(hass.config.path(STORAGE_DIR, f"{DOMAIN}.{entry_id}.state"))


async def async_remove_pairing_file(hass: HomeAssistant, entry_id: str) -> None:
    """Forget the identity of the accessory and who is paired with it."""
    await hass.async_add_executor_job(pairing_file(hass, entry_id).unlink, True)  # noqa: FBT003 -- missing_ok, which the executor cannot name
