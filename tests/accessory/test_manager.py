import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir

from custom_components.homekit_secure_video.accessory import manager as module
from custom_components.homekit_secure_video.const import DOMAIN
from custom_components.homekit_secure_video.ffmpeg import PROCESS_END_SECONDS
from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoAccessoryStatus,
    HomeKitSecureVideoSourceProfile,
)

from ..conftest import CAMERA_MODE, HAP_PORT, PAIRING_CODE, SETUP_ID, SETUP_URI
from ..installation import eventually

STREAM_SOURCE = "homeassistant.components.camera.async_get_stream_source"
EMPTY = HomeKitSecureVideoAccessoryStatus()


@pytest.fixture
def make_manager(hass, config_entry):
    def make():
        return module.HomeKitSecureVideoAccessoryManager(hass, config_entry, "1.2.3")

    return make


@pytest.fixture
def manager(setup_integration):
    return setup_integration.runtime_data.accessory_manager


@pytest.fixture
def ready(
    camera_state,
    mock_accessory_driver,
    mock_camera_accessory,
    mock_data_stream_server,
    mock_source_probe,
):
    """Stand in for everything a setup acquires."""


def _stored_state(entry_id, **overrides):
    return {
        "version": 1,
        "minor_version": 1,
        "key": f"homekit_secure_video.{entry_id}.recording",
        "data": {
            "supported_configuration_fingerprint": "offer",
            "selected_configuration": "AQ==",
            "recording_active": True,
            "recording_audio_active": True,
            "event_snapshots_active": True,
            "homekit_camera_active": True,
            "periodic_snapshots_active": True,
            "source_profile": None,
            **overrides,
        },
    }


async def test_nothing_is_reported_before_the_accessory_starts(make_manager):
    manager = make_manager()

    assert manager.status == EMPTY
    assert manager.recording_diagnostics is None
    assert manager.published_services == ()
    assert manager.data_stream_port is None
    assert await manager.async_probe_camera() == HomeKitSecureVideoSourceProfile()


async def test_status_reflects_the_running_accessory(manager):
    assert manager.status == HomeKitSecureVideoAccessoryStatus(
        pairing_code=PAIRING_CODE,
        setup_uri=SETUP_URI,
        paired=False,
        streaming=False,
        recording=False,
        camera_mode=CAMERA_MODE,
        last_recording=None,
    )


async def test_the_identity_comes_from_the_entry(manager, mock_accessory_driver):
    arguments = module.HomeKitSecureVideoAccessoryDriver.call_args.kwargs

    assert arguments["port"] == HAP_PORT
    assert arguments["pincode"] == PAIRING_CODE.encode()
    assert mock_accessory_driver.state.setup_id == SETUP_ID


async def test_status_listeners_are_notified_and_can_unsubscribe(make_manager):
    manager = make_manager()
    calls = []
    unsubscribe = manager.async_add_status_listener(lambda: calls.append(1))

    await manager.async_stop()
    unsubscribe()
    await manager.async_stop()

    assert calls == [1]


async def test_a_camera_that_is_not_up_yet_defers_the_setup(
    hass, config_entry, ready, mock_data_stream_server
):
    with patch(STREAM_SOURCE, AsyncMock(side_effect=HomeAssistantError("not found"))):
        await hass.config_entries.async_setup(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert config_entry.error_reason_translation_key == "camera_not_available"
    mock_data_stream_server.async_stop.assert_awaited()


async def test_a_camera_without_a_stream_is_still_published(hass, config_entry, ready):
    with patch(STREAM_SOURCE, AsyncMock(return_value=None)):
        await hass.config_entries.async_setup(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.LOADED
    assert ir.async_get(hass).async_get_issue(
        DOMAIN, f"{config_entry.entry_id}_no_stream_source"
    )


async def test_a_step_that_hangs_does_not_block_the_unload(
    manager, mock_accessory_driver, caplog
):
    async def never_returns() -> None:
        await asyncio.Event().wait()

    mock_accessory_driver.async_stop.side_effect = never_returns

    with (
        patch.object(module, "STOP_SECONDS", 0.01),
        patch.object(module._bounded, "__defaults__", (0.01,)),
    ):
        await manager.async_stop()

    assert "Timed out stopping the accessory driver" in caplog.text
    # The driver withdraws the mDNS record first, so the port may still be held.
    mock_accessory_driver.http_server.async_stop.assert_called_once()
    assert manager.status == EMPTY


async def test_a_step_that_fails_does_not_block_the_unload(
    manager, mock_accessory_driver, mock_data_stream_server, caplog
):
    mock_data_stream_server.async_stop.side_effect = OSError("boom")

    await manager.async_stop()

    assert "Failed to stop the data stream server" in caplog.text
    mock_accessory_driver.async_stop.assert_awaited_once()


async def test_the_accessory_stops_even_when_the_driver_never_gets_to_it(
    manager, mock_accessory_driver, mock_camera_accessory
):
    order = []
    mock_accessory_driver.async_stop.side_effect = lambda: order.append("driver")
    mock_camera_accessory.stop.side_effect = lambda: order.append("accessory")

    await manager.async_stop()

    assert order == ["accessory", "driver"]


def test_the_limit_of_the_accessory_is_longer_than_what_it_waits_for():
    """It ends the attempt it calls off and then the recorder, one after the other."""
    assert module.ACCESSORY_STOP_SECONDS > 2 * PROCESS_END_SECONDS


async def test_a_data_stream_server_that_will_not_start_defers_the_setup(
    hass, config_entry, ready, mock_data_stream_server
):
    mock_data_stream_server.async_start.side_effect = OSError("address in use")

    await hass.config_entries.async_setup(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert config_entry.error_reason_translation_key == "publish_failed"
    mock_data_stream_server.async_stop.assert_awaited()


@pytest.mark.parametrize("is_listening", [True, False])
async def test_a_driver_that_never_started_is_taken_apart_by_hand(
    hass,
    config_entry,
    ready,
    mock_accessory_driver,
    mock_camera_accessory,
    is_listening,
):
    mock_accessory_driver.async_start.side_effect = OSError("in use")
    mock_accessory_driver.mdns_service_info = None
    if not is_listening:
        mock_accessory_driver.http_server.server = None

    await hass.config_entries.async_setup(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    mock_camera_accessory.stop.assert_awaited_once()
    mock_accessory_driver.async_stop.assert_not_awaited()
    assert mock_accessory_driver.http_server.async_stop.call_count == is_listening


async def test_a_start_that_is_cancelled_releases_what_it_acquired(
    make_manager, ready, mock_camera_accessory, mock_accessory_driver
):
    mock_accessory_driver.async_start.side_effect = asyncio.Event().wait
    with patch.object(module, "get_ffmpeg_manager"):
        start = asyncio.create_task(make_manager().async_start())
        await eventually(lambda: mock_accessory_driver.async_start.await_count)

        start.cancel()
        await asyncio.gather(start, return_exceptions=True)

    assert start.cancelled()
    mock_camera_accessory.stop.assert_awaited_once()


async def test_a_recorder_that_keeps_failing_becomes_a_repair_issue(
    hass, manager, config_entry, mock_camera_accessory
):
    report_health = mock_camera_accessory.set_recorder_health_callback.call_args.args[0]
    issue = (DOMAIN, f"{config_entry.entry_id}_recorder_unavailable")

    mock_camera_accessory.recording.is_recorder_unhealthy = True
    report_health()
    assert ir.async_get(hass).async_get_issue(*issue) is not None

    mock_camera_accessory.recording.is_recorder_unhealthy = False
    report_health()
    assert ir.async_get(hass).async_get_issue(*issue) is None


async def test_a_new_pairing_starts_without_the_issue_of_the_old_recorder(
    hass, manager, config_entry, mock_camera_accessory
):
    mock_camera_accessory.recording.is_recorder_unhealthy = True
    mock_camera_accessory.set_recorder_health_callback.call_args.args[0]()

    await manager.async_reset_pairing()

    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"{config_entry.entry_id}_recorder_unavailable"
    )


async def test_the_recording_state_is_restored_on_start(
    hass_storage, config_entry, setup_integration_factory
):
    stored = _stored_state(config_entry.entry_id)
    hass_storage[stored["key"]] = stored

    accessory = await setup_integration_factory()

    accessory.restore_recording_state.assert_called_once_with(stored["data"])


async def test_nothing_is_restored_on_a_first_start(
    hass_storage, setup_integration_factory
):
    accessory = await setup_integration_factory()

    accessory.restore_recording_state.assert_not_called()


async def test_a_state_saved_without_a_profile_loads_with_none(
    hass_storage, config_entry, setup_integration_factory
):
    stored = _stored_state(config_entry.entry_id)
    del stored["data"]["source_profile"]
    hass_storage[stored["key"]] = stored

    accessory = await setup_integration_factory()

    restored = accessory.restore_recording_state.call_args.args[0]
    assert restored["source_profile"] is None


async def test_a_recording_state_change_is_saved(
    hass_storage, config_entry, setup_integration_factory
):
    stored = _stored_state(config_entry.entry_id)
    accessory = await setup_integration_factory()
    accessory.recording.state = stored["data"]

    accessory.set_recording_state_changed_callback.call_args.args[0]()
    await config_entry.runtime_data.accessory_manager.async_stop()

    assert hass_storage[stored["key"]]["data"] == stored["data"]


@pytest.mark.parametrize(
    "stored_profile", [{"video_codec": "h264", "width": 640, "height": 480}, None]
)
async def test_a_camera_that_does_not_answer_is_published_as_it_was_known(
    hass_storage,
    config_entry,
    setup_integration_factory,
    mock_source_probe,
    stored_profile,
):
    stored = _stored_state(config_entry.entry_id, source_profile=stored_profile)
    hass_storage[stored["key"]] = stored
    mock_source_probe.return_value = HomeKitSecureVideoSourceProfile()

    await setup_integration_factory()

    source = module.HomeKitSecureVideoCameraAccessory.call_args.args[3]
    assert source.profile == HomeKitSecureVideoSourceProfile(**(stored_profile or {}))


async def test_a_reset_forgets_the_pairing_and_publishes_again(
    hass, hass_storage, config_entry, manager, mock_accessory_driver
):
    stored = _stored_state(config_entry.entry_id)
    hass_storage[stored["key"]] = stored
    file = module.pairing_file(hass, config_entry.entry_id)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("{}", encoding="utf-8")

    await manager.async_reset_pairing()

    assert not file.exists()
    assert stored["key"] not in hass_storage
    assert mock_accessory_driver.async_stop.await_count == 1
    assert mock_accessory_driver.async_start.await_count == 2


async def test_a_reset_that_cannot_republish_hands_over_to_a_reload(
    hass, config_entry, manager, mock_accessory_driver
):
    mock_accessory_driver.async_start.side_effect = OSError("in use")
    mock_accessory_driver.mdns_service_info = None

    with (
        patch.object(hass.config_entries, "async_schedule_reload") as reload,
        pytest.raises(HomeAssistantError) as refusal,
    ):
        await manager.async_reset_pairing()

    assert refusal.value.translation_key == "reset_pairing_failed"
    reload.assert_called_once_with(config_entry.entry_id)


async def test_an_entry_that_is_gone_cannot_be_reset(
    hass, config_entry, manager, mock_accessory_driver
):
    await hass.config_entries.async_unload(config_entry.entry_id)

    with pytest.raises(HomeAssistantError) as refusal:
        await manager.async_reset_pairing()

    assert refusal.value.translation_key == "entry_not_loaded"
    assert mock_accessory_driver.async_start.await_count == 1


async def test_a_released_manager_never_publishes_for_the_next_one(
    manager, config_entry, mock_accessory_driver
):
    """A press may still wait for the lock after the entry was reloaded."""
    await manager.async_stop()
    assert config_entry.state is ConfigEntryState.LOADED

    with pytest.raises(HomeAssistantError):
        await manager.async_reset_pairing()

    assert mock_accessory_driver.async_start.await_count == 1


async def test_a_reset_does_not_publish_for_an_entry_that_is_being_unloaded(
    manager, mock_accessory_driver
):
    stopping = []

    async def unload_starts():
        stopping.append(asyncio.create_task(manager.async_stop()))
        await asyncio.sleep(0)

    mock_accessory_driver.async_stop.side_effect = unload_starts

    await manager.async_reset_pairing()
    await asyncio.gather(*stopping)

    assert mock_accessory_driver.async_start.await_count == 1
    assert manager.status == EMPTY


async def test_nobody_is_told_that_home_assistant_stops(
    manager, mock_camera_accessory, mock_data_stream_server
):
    before = manager.status
    told = []
    manager.async_add_status_listener(lambda: told.append(manager.status))
    mock_data_stream_server.async_stop.side_effect = (
        mock_camera_accessory.set_status_changed_callback.call_args.args[0]
    )

    await manager.async_shut_down()

    mock_data_stream_server.async_stop.assert_awaited_once()
    assert told == []
    # A setup that goes on reads it for the first state of its entities.
    assert manager.status == before != EMPTY
