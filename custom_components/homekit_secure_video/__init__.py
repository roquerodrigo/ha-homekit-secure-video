"""HomeKit Secure Video integration for Home Assistant."""

from typing import TYPE_CHECKING

from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.loader import async_get_loaded_integration

from .accessory import HomeKitSecureVideoAccessoryManager
from .const import DOMAIN
from .coordinators import HomeKitSecureVideoDataUpdateCoordinator
from .ffmpeg import describe_error
from .issues import async_clear_issues
from .migrations import PINNED_IDENTITY_VERSION, async_pin_pairing_identity
from .models import HomeKitSecureVideoData
from .notifications import HomeKitSecureVideoPairingNotification
from .storage import HomeKitSecureVideoRecordingStateStore, async_remove_pairing_file

if TYPE_CHECKING:
    from homeassistant.core import Event, HomeAssistant
    from homeassistant.helpers.device_registry import DeviceEntry

    from .models import HomeKitSecureVideoConfigEntry

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,
    Platform.SENSOR,
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
) -> bool:
    """Set up HomeKit Secure Video from a config entry."""
    accessory_manager = HomeKitSecureVideoAccessoryManager(
        hass, entry, str(async_get_loaded_integration(hass, entry.domain).version)
    )
    coordinator = HomeKitSecureVideoDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        accessory_manager=accessory_manager,
    )
    entry.runtime_data = HomeKitSecureVideoData(
        accessory_manager=accessory_manager,
        coordinator=coordinator,
    )
    entry.async_on_unload(
        accessory_manager.async_add_status_listener(
            coordinator.async_handle_status_change
        )
    )

    async def async_handle_stop(_event: Event) -> None:
        """Take the accessory off the network before Home Assistant is gone."""
        await accessory_manager.async_shut_down()

    # Registered before the accessory starts: Home Assistant does not unload an
    # entry that never finished setting up, nor any entry when it stops itself.
    entry.async_on_unload(accessory_manager.async_stop)
    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, async_handle_stop)
    )

    try:
        await accessory_manager.async_start()
    except OSError as exception:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="publish_failed",
            translation_placeholders={"error": describe_error(exception)},
        ) from exception

    await coordinator.async_config_entry_first_refresh()

    pairing_notification = await HomeKitSecureVideoPairingNotification.async_create(
        hass, coordinator
    )
    entry.async_on_unload(pairing_notification.async_dismiss)
    entry.async_on_unload(
        coordinator.async_add_listener(
            pairing_notification.async_handle_coordinator_update
        )
    )
    pairing_notification.async_handle_coordinator_update()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_migrate_entry(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
) -> bool:
    """Bring entries created by earlier versions up to date."""
    if entry.version > PINNED_IDENTITY_VERSION:
        # Written by a later version, whose pairing code is not ours to replace.
        return False
    async_pin_pairing_identity(hass, entry)
    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
) -> bool:
    """Unload the entities, then withdraw the accessory they show."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    await entry.runtime_data.accessory_manager.async_stop()
    return unloaded


async def async_remove_entry(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
) -> None:
    """Delete the pairing, the recording state and the issues of a removed entry."""
    await async_remove_pairing_file(hass, entry.entry_id)
    await HomeKitSecureVideoRecordingStateStore(hass, entry.entry_id).async_remove()
    async_clear_issues(hass, entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: HomeKitSecureVideoConfigEntry,
    device_entry: DeviceEntry,
) -> bool:
    """
    Allow deleting devices this entry no longer provides.

    Home Assistant hides the "delete device" button unless the integration
    implements this hook. Each entry publishes exactly one accessory, keyed by
    the entry id, so that device is refused — deleting it would leave the
    published accessory without entities — and anything else left behind by an
    earlier version of the integration is allowed to go.
    """
    return (DOMAIN, entry.entry_id) not in device_entry.identifiers
