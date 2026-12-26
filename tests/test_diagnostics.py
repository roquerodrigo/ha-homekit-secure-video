import json
from dataclasses import asdict, replace
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
)

from custom_components.homekit_secure_video.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoAccessoryStatus,
)

from .conftest import (
    CAMERA_ENTITY_ID,
    CAMERA_MODE,
    DATA_STREAM_PORT,
    DOORBELL_ENTITY_ID,
    HAP_PORT,
    MOTION_ENTITY_ID,
    PAIRING_CODE,
    RECORDING_DIAGNOSTICS,
    SETUP_ID,
    SETUP_URI,
    SOURCE_PROFILE,
)

STREAM_SOURCE = "homeassistant.components.camera.async_get_stream_source"
REDACTED = "**REDACTED**"


async def test_the_dump_describes_the_accessory(
    hass, hass_client, setup_integration, mock_camera_accessory
):
    service = MagicMock()
    service.display_name = "DataStreamTransportManagement"
    mock_camera_accessory.services = [service]

    diagnostics = await get_diagnostics_for_config_entry(
        hass, hass_client, setup_integration
    )

    assert diagnostics == {
        "entry": {
            "version": 3,
            "domain": "homekit_secure_video",
            "state": "loaded",
            "data": {
                "camera_entity_id": REDACTED,
                "motion_entity_id": REDACTED,
                "doorbell_entity_id": REDACTED,
                "port": HAP_PORT,
                "pairing_code": REDACTED,
                "setup_id": REDACTED,
            },
            "options": {},
        },
        "accessory": {
            "paired": False,
            "streaming": False,
            "recording": False,
            "camera_mode": CAMERA_MODE,
            "last_recording": None,
        },
        "services": ["DataStreamTransportManagement"],
        "data_stream_port": DATA_STREAM_PORT,
        "camera_source": asdict(SOURCE_PROFILE),
        "recording": RECORDING_DIAGNOSTICS,
    }


async def test_nothing_that_pairs_or_identifies_is_in_the_dump(hass, setup_integration):
    dump = json.dumps(await async_get_config_entry_diagnostics(hass, setup_integration))

    for secret in (
        PAIRING_CODE,
        SETUP_ID,
        SETUP_URI,
        CAMERA_ENTITY_ID,
        MOTION_ENTITY_ID,
        DOORBELL_ENTITY_ID,
        setup_integration.title,
        "rtsp://",
    ):
        assert secret not in dump


async def test_the_last_recording_is_dated(
    hass, setup_integration, mock_camera_accessory
):
    ended = datetime(2026, 8, 21, 15, 30, tzinfo=UTC)
    mock_camera_accessory.recording.last_recording = ended

    dump = await async_get_config_entry_diagnostics(hass, setup_integration)

    assert dump["accessory"]["last_recording"] == ended.isoformat()


async def test_a_camera_that_is_not_available_does_not_fail_the_dump(
    hass, setup_integration
):
    with patch(STREAM_SOURCE, AsyncMock(side_effect=HomeAssistantError)):
        dump = await async_get_config_entry_diagnostics(hass, setup_integration)

    assert dump["camera_source"] is None
    assert dump["recording"] == RECORDING_DIAGNOSTICS


async def test_an_entry_that_never_loaded_only_describes_itself(hass, config_entry):
    dump = await async_get_config_entry_diagnostics(hass, config_entry)

    assert dump.keys() == {"entry"}
    assert dump["entry"]["state"] == "not_loaded"


def test_the_status_never_shows_the_code_in_a_log():
    status = replace(
        HomeKitSecureVideoAccessoryStatus(),
        pairing_code=PAIRING_CODE,
        setup_uri=SETUP_URI,
    )

    assert PAIRING_CODE not in repr(status)
    assert SETUP_URI not in repr(status)
