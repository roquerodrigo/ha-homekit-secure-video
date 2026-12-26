"""Config flow for homekit_secure_video."""

from typing import TYPE_CHECKING, cast

from homeassistant import config_entries
from homeassistant.components.camera import CameraEntityFeature
from homeassistant.const import ATTR_SUPPORTED_FEATURES, CONF_PORT
from pyhap.util import generate_pincode, generate_setup_id

from .const import (
    CONF_CAMERA_ENTITY_ID,
    CONF_PAIRING_CODE,
    CONF_REENCODE,
    CONF_SETUP_ID,
    DEFAULT_REENCODE,
    DOMAIN,
)
from .flows import async_find_free_port, build_camera_schema, split_streaming_options

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .models import HomeKitSecureVideoConfigData, HomeKitSecureVideoConfigEntry


class HomeKitSecureVideoFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for HomeKit Secure Video."""

    VERSION = 3

    # The narrowed ``HomeKitSecureVideoConfigData`` parameter is intentional
    # — HA's base class declares ``dict[str, Any] | None`` here, and we trade
    # strict LSP compliance for stronger typing of our own user_input schema.
    async def async_step_user(  # type: ignore[override]
        self,
        user_input: HomeKitSecureVideoConfigData | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Pick the camera to publish and reserve a port for its accessory."""
        errors: dict[str, str] = {}

        if user_input is not None:
            camera_entity_id = user_input["camera_entity_id"]
            errors = self._validate_camera(camera_entity_id)
            if not errors:
                await self.async_set_unique_id(camera_entity_id)
                self._abort_if_unique_id_configured()
                port = await async_find_free_port(self.hass)
                if port is None:
                    errors = {"base": "no_free_port"}
                else:
                    reencode = dict(user_input).pop(CONF_REENCODE, DEFAULT_REENCODE)
                    camera = {
                        key: value
                        for key, value in user_input.items()
                        if key != CONF_REENCODE
                    }
                    return self.async_create_entry(
                        title=self._camera_name(camera_entity_id),
                        options={CONF_REENCODE: bool(reencode)},
                        data={
                            **camera,
                            CONF_PORT: port,
                            # HAP-python regenerates both on every start, which
                            # would silently invalidate the code and QR code
                            # this integration publishes as entities.
                            CONF_PAIRING_CODE: generate_pincode().decode(),
                            CONF_SETUP_ID: generate_setup_id(),
                        },
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=build_camera_schema(user_input, include_reencode=True),
            errors=errors,
        )

    async def async_step_reconfigure(
        self,
        user_input: HomeKitSecureVideoConfigData | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Let the user change the camera and triggers of an entry."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        existing = cast("HomeKitSecureVideoConfigData", entry.data)

        if user_input is not None:
            camera_entity_id = user_input["camera_entity_id"]
            errors = self._validate_camera(camera_entity_id)
            if not errors and self._is_taken_by_another_entry(camera_entity_id, entry):
                errors = {CONF_CAMERA_ENTITY_ID: "already_configured"}
            if not errors:
                camera, streaming = split_streaming_options(dict(user_input))
                # The camera block is replaced rather than merged so clearing
                # the motion sensor actually drops it from the entry.
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=camera_entity_id,
                    title=self._camera_name(camera_entity_id),
                    data={
                        **camera,
                        CONF_PORT: existing["port"],
                        CONF_PAIRING_CODE: existing["pairing_code"],
                        CONF_SETUP_ID: existing["setup_id"],
                    },
                    options={**entry.options, **streaming},
                )

        camera_defaults = existing
        streaming_defaults: Mapping[str, object] = entry.options
        if user_input is not None:
            submitted, streaming = split_streaming_options(dict(user_input))
            camera_defaults = cast("HomeKitSecureVideoConfigData", submitted)
            streaming_defaults = streaming

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=build_camera_schema(
                camera_defaults, streaming_options=streaming_defaults
            ),
            errors=errors,
        )

    def _is_taken_by_another_entry(
        self, camera_entity_id: str, entry: HomeKitSecureVideoConfigEntry
    ) -> bool:
        """Return whether a different entry already publishes this camera."""
        configured = self.hass.config_entries.async_entry_for_domain_unique_id(
            DOMAIN, camera_entity_id
        )
        return configured is not None and configured.entry_id != entry.entry_id

    def _validate_camera(self, camera_entity_id: str) -> dict[str, str]:
        """Check the camera exists and can serve a stream."""
        state = self.hass.states.get(camera_entity_id)
        if state is None:
            return {CONF_CAMERA_ENTITY_ID: "camera_not_found"}

        supported_features = int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0))
        if not supported_features & CameraEntityFeature.STREAM:
            return {CONF_CAMERA_ENTITY_ID: "camera_without_stream"}
        return {}

    def _camera_name(self, camera_entity_id: str) -> str:
        """Return the friendly name to publish the accessory under."""
        state = self.hass.states.get(camera_entity_id)
        return state.name if state is not None else camera_entity_id
