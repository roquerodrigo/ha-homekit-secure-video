"""Form schema of the camera and of what triggers its recordings."""

from typing import TYPE_CHECKING

import probatio
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import Platform
from homeassistant.helpers import selector

from ..const import (
    CONF_ALWAYS_ON_MOTION,
    CONF_CAMERA_ENTITY_ID,
    CONF_DOORBELL_ENTITY_ID,
    CONF_MOTION_ENTITY_ID,
    CONF_REENCODE,
    DEFAULT_ALWAYS_ON_MOTION,
    DEFAULT_REENCODE,
)
from .streaming_options import streaming_options_fields

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ..models import HomeKitSecureVideoConfigData
    from .form_fields import FormFields


def build_camera_schema(
    default_config: HomeKitSecureVideoConfigData | None = None,
    *,
    include_reencode: bool = False,
    streaming_options: Mapping[str, object] | None = None,
) -> probatio.Schema:
    """
    Build the camera selection schema, optionally pre-filled.

    Re-encoding is offered when adding a camera, so a compatible one need not
    pay for it from the start; afterwards it is changed in the reconfigure
    step, and it is stored in the entry options either way.
    """
    camera_default = (
        default_config["camera_entity_id"] if default_config else probatio.UNDEFINED
    )
    # The motion sensor is offered as a suggestion rather than a default:
    # a default would be re-applied on submit, making the field impossible
    # to clear.
    motion_marker = probatio.Optional(
        CONF_MOTION_ENTITY_ID,
        description={"suggested_value": default_config.get("motion_entity_id")}
        if default_config
        else None,
    )
    doorbell_marker = probatio.Optional(
        CONF_DOORBELL_ENTITY_ID,
        description={"suggested_value": default_config.get(CONF_DOORBELL_ENTITY_ID)}
        if default_config
        else None,
    )
    always_on_default = (
        default_config.get("always_on_motion", DEFAULT_ALWAYS_ON_MOTION)
        if default_config
        else DEFAULT_ALWAYS_ON_MOTION
    )
    fields: FormFields = {
        probatio.Required(
            CONF_CAMERA_ENTITY_ID, default=camera_default
        ): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=Platform.CAMERA),
        ),
        motion_marker: selector.EntitySelector(
            selector.EntitySelectorConfig(
                domain=Platform.BINARY_SENSOR,
                device_class=BinarySensorDeviceClass.MOTION,
            ),
        ),
        doorbell_marker: selector.EntitySelector(
            selector.EntitySelectorConfig(domain=Platform.BINARY_SENSOR)
        ),
        probatio.Optional(
            CONF_ALWAYS_ON_MOTION, default=always_on_default
        ): selector.BooleanSelector(),
    }
    if include_reencode:
        reencode_default = (
            default_config.get(CONF_REENCODE, DEFAULT_REENCODE)
            if default_config
            else DEFAULT_REENCODE
        )
        fields[probatio.Optional(CONF_REENCODE, default=reencode_default)] = (
            selector.BooleanSelector()
        )
    if streaming_options is not None:
        fields.update(streaming_options_fields(streaming_options))
    return probatio.Schema(fields)
