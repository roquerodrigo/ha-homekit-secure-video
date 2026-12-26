"""Diagnostics support for homekit_secure_video."""

from typing import TYPE_CHECKING, cast

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.exceptions import HomeAssistantError

from .const import CONF_PAIRING_CODE
from .storage import encode_source_profile

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .accessory import HomeKitSecureVideoAccessoryManager
    from .models import (
        HomeKitSecureVideoAccessoryDiagnostics,
        HomeKitSecureVideoConfigEntry,
        HomeKitSecureVideoDiagnosticsPayload,
        HomeKitSecureVideoSourceProfileData,
        JsonObject,
    )

TO_REDACT: frozenset[str] = frozenset({CONF_PAIRING_CODE})


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: HomeKitSecureVideoConfigEntry,
) -> HomeKitSecureVideoDiagnosticsPayload:
    """Return diagnostics for a config entry."""
    payload: HomeKitSecureVideoDiagnosticsPayload = {
        "entry": {
            "title": entry.title,
            "version": entry.version,
            "domain": entry.domain,
            "state": entry.state.value,
            "data": cast("JsonObject", async_redact_data(entry.data, TO_REDACT)),
            "options": dict(entry.options),
        }
    }
    manager = entry.runtime_data.accessory_manager
    payload["accessory"] = _describe_accessory(manager)
    payload["services"] = list(manager.published_services)
    payload["data_stream_port"] = manager.data_stream_port
    payload["camera_source"] = await _async_describe_source(manager)
    recording = manager.recording_diagnostics
    if recording is not None:
        payload["recording"] = recording
    return payload


def _describe_accessory(
    manager: HomeKitSecureVideoAccessoryManager,
) -> HomeKitSecureVideoAccessoryDiagnostics:
    """Return the status without what pairs with the accessory."""
    status = manager.status
    return {
        "paired": status.paired,
        "streaming": status.streaming,
        "recording": status.recording,
        "camera_mode": status.camera_mode,
        "last_recording": (
            status.last_recording.isoformat() if status.last_recording else None
        ),
    }


async def _async_describe_source(
    manager: HomeKitSecureVideoAccessoryManager,
) -> HomeKitSecureVideoSourceProfileData | None:
    """Return what the camera sends, or None while it is not available."""
    try:
        return encode_source_profile(await manager.async_probe_camera())
    except HomeAssistantError:
        return None
