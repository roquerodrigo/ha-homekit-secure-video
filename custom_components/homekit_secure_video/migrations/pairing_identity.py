"""Pins the pairing code and the setup id on the entry."""

from typing import TYPE_CHECKING, Final

from homeassistant.const import Platform
from homeassistant.helpers import entity_registry as er
from pyhap.util import generate_pincode, generate_setup_id

from ..const import CONF_PAIRING_CODE, CONF_SETUP_ID, DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import HomeKitSecureVideoConfigEntry

PINNED_IDENTITY_VERSION: Final = 3


def async_pin_pairing_identity(
    hass: HomeAssistant, entry: HomeKitSecureVideoConfigEntry
) -> None:
    """
    Bring an entry of version 1 or 2 up to date.

    Version 2 pinned the pairing code and the setup id on the entry. Version 3
    drops the sensor that published the code as entity state, and replaces the
    code that sensor recorded in history with a fresh one; existing pairings
    do not depend on it.
    """
    entity_registry = er.async_get(hass)
    entity_id = entity_registry.async_get_entity_id(
        Platform.SENSOR, DOMAIN, f"{entry.entry_id}_pairing_code"
    )
    if entity_id is not None:
        entity_registry.async_remove(entity_id)
    hass.config_entries.async_update_entry(
        entry,
        data={
            **entry.data,
            CONF_PAIRING_CODE: generate_pincode().decode(),
            CONF_SETUP_ID: entry.data.get(CONF_SETUP_ID) or generate_setup_id(),
        },
        version=PINNED_IDENTITY_VERSION,
    )
